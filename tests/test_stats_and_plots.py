"""Unit tests for McNemar's test, Wilcoxon signed-rank, Vargha-Delaney A12, and plot/LaTeX output."""

from pathlib import Path

from src.evaluation.stats_and_plots import (
    analyze_evaluation_records,
    mcnemar_exact,
    paired_proportion_diff_ci,
    paired_wilcoxon_summary,
    vargha_delaney_a12,
)


def test_mcnemar_and_a12():
    res = mcnemar_exact([True, False, False, False, False, False, False],
                        [True, True, True, True, True, True, True])
    assert res["ast_only_valid"] == 6
    assert res["raw_only_valid"] == 0
    assert res["p_value"] < 0.05
    assert "diff_wald_ci_95" in res and "diff_newcombe_ci_95" in res

    assert vargha_delaney_a12([0.8, 0.9, 0.7], [0.2, 0.3, 0.4]) == 1.0
    assert vargha_delaney_a12([0.5, 0.5], [0.5, 0.5]) == 0.5

    # Verify exact 75-bug strict and LIBRO paired-difference 95% CIs
    strict_diff = paired_proportion_diff_ci(both_valid=33, ast_only=11, raw_only=10, both_invalid=21)
    assert strict_diff["diff_ast_minus_raw"] == 0.0133
    assert strict_diff["diff_wald_ci_95"] == [-0.1064, 0.1331]
    assert strict_diff["diff_newcombe_ci_95"] == [-0.104, 0.13]

    libro_diff = paired_proportion_diff_ci(both_valid=39, ast_only=12, raw_only=9, both_invalid=15)
    assert libro_diff["diff_ast_minus_raw"] == 0.04
    assert libro_diff["diff_wald_ci_95"] == [-0.0794, 0.1594]
    assert libro_diff["diff_newcombe_ci_95"] == [-0.0783, 0.1567]


def test_analyze_evaluation_records_generates_tables_and_plots(tmp_path: Path):
    records = [
        {
            "bug_key": f"Lang-{i}",
            "project": "Lang",
            "verdicts": {
                "raw_diff": {"is_valid_libro": True, "is_valid_strict_assertion": True},
                "ast_edit": {"is_valid_libro": True, "is_valid_strict_assertion": True},
            },
            "fdg": {
                "raw_diff": {
                    "ochiai": {"fdg": 0.45 + 0.01 * i, "delta_ap": 0.05, "baseline_best_rank": 5, "augmented_best_rank": 3},
                    "dstar": {"fdg": 0.44 + 0.01 * i, "delta_ap": 0.04},
                },
                "ast_edit": {
                    "ochiai": {"fdg": 0.62 + 0.01 * i, "delta_ap": 0.14, "baseline_best_rank": 5, "augmented_best_rank": 1},
                    "dstar": {"fdg": 0.60 + 0.01 * i, "delta_ap": 0.12},
                },
            },
        }
        for i in range(1, 7)
    ]

    summary = analyze_evaluation_records(records, tmp_path)
    assert summary["rq2_fdg_ochiai_paired"]["n_paired"] == 6
    assert summary["rq2_fdg_ochiai_paired"]["a12"] > 0.71
    assert "rank_biserial" in summary["rq2_fdg_ochiai_paired"]
    assert "bca_ci_95" in summary["rq2_fdg_ochiai_paired"]
    assert "raw_ci_95" in summary["rq1_strict_assertion_validity"]
    assert "rq2_split_ochiai_paired" in summary
    assert "rq2_cover_ochiai_paired" in summary
    assert "rq2_delta_rank_ochiai_paired" in summary
    assert "composite_end_to_end_e_fdg" in summary
    assert "practical_equivalence" not in summary
    assert "rq2_expected_fdg_global" in summary
    assert summary["rq2_expected_fdg_global"]["n_paired"] == 6
    assert "rq1_by_project" in summary and "Lang" in summary["rq1_by_project"]
    assert "rq1_by_project_strict" in summary and "Lang" in summary["rq1_by_project_strict"]
    assert "rq1_failure_modes" in summary
    assert "rq2_sign_test_ochiai" in summary
    assert summary["rq2_sign_test_ochiai"]["n_positive_ast"] == 6
    assert "rq2_tost_ochiai" not in summary
    assert "rq2_acc_at_n" in summary
    assert summary["rq2_acc_at_n"]["acc@1"]["ast_edit"] == 6
    assert (tmp_path / "table_rq1.tex").exists()
    assert (tmp_path / "table_rq2.tex").exists()
    assert (tmp_path / "table_summary_metrics.tex").exists()
    assert (tmp_path / "rq1_validity_comparison.png").exists()
    assert (tmp_path / "rq2_fdg_paired.png").exists()


def test_analyze_evaluation_filters_unexecuted_bugs(tmp_path: Path):
    records = [
        {
            "bug_key": "Lang-1",
            "project": "Lang",
            "verdicts": {
                "raw_diff": {"is_valid_libro": True, "is_valid_strict_assertion": True},
                "ast_edit": {"is_valid_libro": True, "is_valid_strict_assertion": True},
            },
            "fdg": {},
        },
        {
            "bug_key": "Lang-2",
            "project": "Lang",
            "verdicts": {},  # Unexecuted bug
            "fdg": {},
        },
    ]
    summary = analyze_evaluation_records(records, tmp_path)
    # Total evaluated should be 1, not 2
    assert summary["rq1_libro_validity"]["n_total"] == 1
    assert summary["rq1_libro_validity"]["both_valid"] == 1


def test_update_readme_renders_summary_from_json(tmp_path: Path):
    import json
    from scripts.update_readme_stats import render_empirical_section, update_readme

    summary = {
        "rq1_strict_assertion_validity": {"n_total": 10, "both_valid": 2, "raw_only_valid": 3, "ast_only_valid": 1, "raw_rate": 0.5, "ast_rate": 0.3, "p_value": 0.625},
        "rq1_libro_validity": {"n_total": 10, "both_valid": 3, "raw_only_valid": 3, "ast_only_valid": 1, "raw_rate": 0.6, "ast_rate": 0.4, "p_value": 0.625},
        "rq1_by_project_strict": {"Lang": {"n_total": 10, "raw_rate": 0.5, "ast_rate": 0.3}},
        "rq1_by_project": {"Lang": {"n_total": 10, "raw_rate": 0.6, "ast_rate": 0.4}},
        "rq2_fdg_ochiai_paired": {"n_paired": 2, "raw_mean": 0.42, "ast_mean": 0.44, "p_value": 0.5, "a12": 0.6},
        "rq2_fdg_dstar_paired": {"n_paired": 2, "raw_mean": 0.41, "ast_mean": 0.43, "p_value": 0.5, "a12": 0.6},
        "rq2_delta_ap_ochiai_paired": {"n_paired": 2, "raw_mean": 0.05, "ast_mean": 0.08, "p_value": 0.5, "a12": 0.6},
        "rq2_sign_test_ochiai": {"n_positive_ast": 1, "n_exact_ties": 1, "n_negative_raw": 0, "p_value_two_sided": 1.0},
        "rq2_expected_fdg_global": {"raw_mean": 0.21, "ast_mean": 0.13, "p_value": 0.25, "a12": 0.45},
        "rq2_acc_at_n": {"acc@3": {"baseline": 1, "raw_diff": 2, "ast_edit": 2, "delta_raw": 1, "delta_ast": 1}},
        "rq3_efficiency": {"raw_diff": {"mean_tokens": 20000, "mean_attempts": 2.5}, "ast_edit": {"mean_tokens": 18000, "mean_attempts": 2.6}, "token_reduction_pct": 10.0},
    }
    excl = {"total_curated_initial": 12, "exclusion_counts": {"api_quota_exhausted_aborted": 2}}
    s_path = tmp_path / "summary.json"
    e_path = tmp_path / "excl.json"
    r_path = tmp_path / "README.md"
    s_path.write_text(json.dumps(summary), encoding="utf-8")
    e_path.write_text(json.dumps(excl), encoding="utf-8")
    r_path.write_text("# Title\n\n---\n\n## Empirical Results Summary\nold\n\n---\n\n## Footer\n", encoding="utf-8")

    out = update_readme(r_path, s_path, e_path, tmp_path / "missing_meta.json")
    assert "50.0%" in out and "30.0%" in out
    assert "1 AST wins / 1 ties / 0 raw wins" in out
    assert "TOST" not in out
    assert "**10.0% reduction** with AST" in out
    assert "**18,000 tokens**" in out


def test_update_readme_uses_run_metadata_and_handles_token_overhead(tmp_path: Path):
    import json
    from scripts.update_readme_stats import update_readme

    summary = {
        "rq1_strict_assertion_validity": {"n_total": 75, "both_valid": 33, "raw_only_valid": 10, "ast_only_valid": 11, "raw_rate": 0.5733, "ast_rate": 0.5867, "p_value": 1.0},
        "rq1_libro_validity": {"n_total": 75, "both_valid": 39, "raw_only_valid": 9, "ast_only_valid": 12, "raw_rate": 0.64, "ast_rate": 0.68, "p_value": 0.6636},
        "rq1_by_project_strict": {
            "Lang": {"n_total": 38, "raw_rate": 0.5263, "ast_rate": 0.5789},
            "Math": {"n_total": 37, "raw_rate": 0.6216, "ast_rate": 0.5946},
        },
        "rq1_by_project": {
            "Lang": {"n_total": 38, "raw_valid": 24, "ast_valid": 27, "raw_rate": 0.6316, "ast_rate": 0.7105},
            "Math": {"n_total": 37, "raw_valid": 24, "ast_valid": 24, "raw_rate": 0.6486, "ast_rate": 0.6486},
        },
        "rq2_fdg_ochiai_paired": {"n_paired": 33, "raw_mean": 0.515, "ast_mean": 0.5131, "p_value": 0.499, "a12": 0.4968},
        "rq2_fdg_dstar_paired": {"n_paired": 33, "raw_mean": 0.5023, "ast_mean": 0.5003, "p_value": 0.398, "a12": 0.494},
        "rq2_delta_ap_ochiai_paired": {"n_paired": 33, "raw_mean": 0.035, "ast_mean": 0.0377, "p_value": 0.593, "a12": 0.4908},
        "rq2_sign_test_ochiai": {"n_positive_ast": 3, "n_exact_ties": 26, "n_negative_raw": 4, "p_value_two_sided": 1.0},
        "rq2_expected_fdg_global": {"raw_mean": 0.2955, "ast_mean": 0.2942, "p_value": 0.6819, "a12": 0.4859},
        "rq2_acc_at_n": {"acc@3": {"baseline": 26, "raw_diff": 27, "ast_edit": 28, "delta_raw": 1, "delta_ast": 2}},
        "rq3_efficiency": {"raw_diff": {"n_trials": 75, "mean_tokens": 18056.9, "mean_attempts": 2.09}, "ast_edit": {"n_trials": 75, "mean_tokens": 21975.8, "mean_attempts": 2.21}, "token_reduction_pct": -21.7},
    }
    excl = {
        "total_scanned": 139,
        "included": 75,
        "exclusion_counts": {"excluded_multi_method": 61, "excluded_gumtree_fail": 3},
    }
    eval_meta = {
        "evaluation_config": {
            "include_passing_baseline_tests": True,
            "fdg_use_full_relevant_suite": True,
            "fdg_max_passing_tests": 50,
        }
    }
    run_meta = {
        "config_path": "configs/experiment.yaml",
        "conditions": ["raw_diff", "ast_edit"],
        "repeats": 1,
        "num_bugs": 75,
        "agent": {"model": "gpt-5.2", "temperature": 0.0, "inline_enclosing_method": True},
        "dataset": {"filter_ast_header_noise": True},
    }
    s_path = tmp_path / "summary.json"
    e_path = tmp_path / "excl.json"
    em_path = tmp_path / "evaluation_metadata.json"
    rm_path = tmp_path / "run_metadata.json"
    r_path = tmp_path / "README.md"
    s_path.write_text(json.dumps(summary), encoding="utf-8")
    e_path.write_text(json.dumps(excl), encoding="utf-8")
    em_path.write_text(json.dumps(eval_meta), encoding="utf-8")
    rm_path.write_text(json.dumps(run_meta), encoding="utf-8")
    r_path.write_text("# Title\n\n<!-- BEGIN_AUTOGEN_RESULTS -->\nstale\n<!-- END_AUTOGEN_RESULTS -->\n", encoding="utf-8")

    # Omit run_meta_path to verify auto-discovery from eval_meta_path.parent
    out = update_readme(r_path, s_path, e_path, em_path)
    assert "Full 75-Bug Rerun" in out
    assert "`gpt-5.2`" in out
    assert "`configs/experiment.yaml`" in out
    assert "Apache Commons-Lang (38 bugs) and Commons-Math (37 bugs)" in out
    assert "150 total trials" in out
    assert "GPT-4o" not in out and "gpt-4o" not in out
    assert "pilot_65" not in out and "Initial 65-Bug Pilot" not in out
    assert "| **Strict Assertion Validity (Primary, RQ1)** | 57.3% (43/75) | **58.7%** (44/75) |" in out
    assert "| **LIBRO Fail/Pass Validity (Secondary, RQ1)** | 64.0% (48/75) | **68.0%** (51/75) |" in out
    assert "| **Expected Diagnosability $E[\\text{FDG}]$ (Strict, $N=75$)** | **0.2955** | 0.2942 |" in out
    assert "| **Mean Token Overhead (RQ3)** | **18,057 tokens** | 21,976 tokens | **+21.7% overhead** with AST" in out
    assert "-21.7% reduction" not in out
    assert "no significant difference between AST edit scripts and raw unified diffs on strict assertion validity" in out
    assert "71.1%" in out
    assert "7 of 33 pairs differ" in out
    assert "The 150 original trials do not record the request settings." in out


def test_paired_a12_and_dstar_map_exported(tmp_path: Path):
    # Paired A12: AST wins 1, ties 2, loses 1 -> (1 + 0.5*2) / 4 = 0.5
    records = []
    raw_fdgs = [0.2, 0.5, 0.5, 0.9]
    ast_fdgs = [0.8, 0.5, 0.5, 0.1]
    for i in range(4):
        records.append(
            {
                "bug_key": f"Lang-{i+1}",
                "project": "Lang",
                "verdicts": {
                    "raw_diff": {"is_valid_libro": True, "is_valid_strict_assertion": True},
                    "ast_edit": {"is_valid_libro": True, "is_valid_strict_assertion": True},
                },
                "fdg": {
                    "raw_diff": {
                        "ochiai": {"fdg": raw_fdgs[i], "delta_ap": 0.1, "baseline_ap": 0.4, "augmented_ap": 0.5, "baseline_best_rank": 3, "augmented_best_rank": 1},
                        "dstar": {"fdg": raw_fdgs[i], "delta_ap": 0.1, "baseline_ap": 0.4, "augmented_ap": 0.5, "baseline_best_rank": 3, "augmented_best_rank": 1},
                    },
                    "ast_edit": {
                        "ochiai": {"fdg": ast_fdgs[i], "delta_ap": 0.05, "baseline_ap": 0.4, "augmented_ap": 0.45, "baseline_best_rank": 3, "augmented_best_rank": 2},
                        "dstar": {"fdg": ast_fdgs[i], "delta_ap": 0.05, "baseline_ap": 0.4, "augmented_ap": 0.45, "baseline_best_rank": 3, "augmented_best_rank": 2},
                    },
                },
            }
        )
    summary = analyze_evaluation_records(records, tmp_path / "figs_dstar")
    assert summary["rq2_fdg_ochiai_paired"]["a12"] == 0.5
    assert summary["rq2_map_dstar"] == {"baseline": 0.4, "raw_diff": 0.5, "ast_edit": 0.45}
    assert summary["rq2_acc_at_n_dstar"]["acc@1"]["raw_diff"] == 4
    assert summary["rq2_acc_at_n_dstar"]["acc@1"]["ast_edit"] == 0


def test_table_summary_metrics_dynamic_bolding_and_token_overhead(tmp_path: Path):
    import json

    # Case 1: AST higher on RQ1, Raw higher on E[FDG], Raw lower on tokens (AST overhead +21.7%)
    records = []
    for i in range(4):
        # 2 both valid (Raw higher FDG so Raw wins E[FDG]), 1 ast-only valid, 1 neither valid -> Raw 2/4 (50%), AST 3/4 (75%)
        raw_v = i < 2
        ast_v = i < 3
        records.append(
            {
                "bug_key": f"Lang-{i+1}",
                "project": "Lang",
                "verdicts": {
                    "raw_diff": {"is_valid_libro": raw_v, "is_valid_strict_assertion": raw_v},
                    "ast_edit": {"is_valid_libro": ast_v, "is_valid_strict_assertion": ast_v},
                },
                "fdg": {
                    "raw_diff": {"ochiai": {"fdg": 0.9, "delta_ap": 0.1}, "dstar": {"fdg": 0.9}},
                    "ast_edit": {"ochiai": {"fdg": 0.4, "delta_ap": 0.05}, "dstar": {"fdg": 0.4}},
                },
            }
        )

    trials_dir = tmp_path / "trials"
    trials_dir.mkdir()
    for i in range(4):
        (trials_dir / f"Lang-{i+1}__raw_diff.json").write_text(
            json.dumps({"prompt_tokens": 900, "completion_tokens": 100, "num_run_test_attempts": 2, "num_get_context_calls": 1, "wall_time_sec": 5.0}),
            encoding="utf-8",
        )
        (trials_dir / f"Lang-{i+1}__ast_edit.json").write_text(
            json.dumps({"prompt_tokens": 1100, "completion_tokens": 117, "num_run_test_attempts": 2, "num_get_context_calls": 1, "wall_time_sec": 6.0}),
            encoding="utf-8",
        )

    out_dir = tmp_path / "figs1"
    analyze_evaluation_records(records, out_dir, trials_dir=trials_dir)
    tex1 = (out_dir / "table_summary_metrics.tex").read_text(encoding="utf-8")
    assert r"& 50.0\% (2/4) & \textbf{75.0\%} (3/4)" in tex1
    assert r"& \textbf{0.4500} & 0.3000" in tex1
    assert r"& \textbf{1,000} & 1,217 & $+21.7\%$ overhead for AST" in tex1
    assert "$--" not in tex1

    # Case 2: Raw higher on RQ1, AST higher on E[FDG], AST lower on tokens (-20.0% for AST)
    records2 = []
    for i in range(4):
        raw_v = i < 3
        ast_v = i < 2
        records2.append(
            {
                "bug_key": f"Math-{i+1}",
                "project": "Math",
                "verdicts": {
                    "raw_diff": {"is_valid_libro": raw_v, "is_valid_strict_assertion": raw_v},
                    "ast_edit": {"is_valid_libro": ast_v, "is_valid_strict_assertion": ast_v},
                },
                "fdg": {
                    "raw_diff": {"ochiai": {"fdg": 0.4, "delta_ap": 0.05}, "dstar": {"fdg": 0.4}},
                    "ast_edit": {"ochiai": {"fdg": 0.9, "delta_ap": 0.1}, "dstar": {"fdg": 0.9}},
                },
            }
        )
    trials_dir2 = tmp_path / "trials2"
    trials_dir2.mkdir()
    for i in range(4):
        (trials_dir2 / f"Math-{i+1}__raw_diff.json").write_text(
            json.dumps({"prompt_tokens": 900, "completion_tokens": 100, "num_run_test_attempts": 2, "num_get_context_calls": 1, "wall_time_sec": 5.0}),
            encoding="utf-8",
        )
        (trials_dir2 / f"Math-{i+1}__ast_edit.json").write_text(
            json.dumps({"prompt_tokens": 700, "completion_tokens": 100, "num_run_test_attempts": 2, "num_get_context_calls": 1, "wall_time_sec": 4.0}),
            encoding="utf-8",
        )

    out_dir2 = tmp_path / "figs2"
    analyze_evaluation_records(records2, out_dir2, trials_dir=trials_dir2)
    tex2 = (out_dir2 / "table_summary_metrics.tex").read_text(encoding="utf-8")
    assert r"& \textbf{75.0\%} (3/4) & 50.0\% (2/4)" in tex2
    assert r"& 0.3000 & \textbf{0.4500}" in tex2
    assert r"& 1,000 & \textbf{800} & $-20.0\%$ for AST" in tex2


def test_paired_wilcoxon_all_zero_diffs_graceful():
    res = paired_wilcoxon_summary([0.5, 0.5, 0.5], [0.5, 0.5, 0.5])
    assert res["p_value"] == 1.0
    assert res["rank_biserial"] == 0.0
    assert res["bca_ci_95"] == [0.0, 0.0]
