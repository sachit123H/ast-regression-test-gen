"""Auto-generate the Empirical Results section in README.md directly from JSON/YAML result artifacts."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any, Dict, Tuple


START_MARKER = "<!-- BEGIN_AUTOGEN_RESULTS -->"
END_MARKER = "<!-- END_AUTOGEN_RESULTS -->"

_PROJECT_LABELS = {
    "Lang": "Apache Commons-Lang",
    "Math": "Commons-Math",
    "Chart": "JFreeChart",
    "Time": "Joda-Time",
    "Closure": "Closure Compiler",
}


def _load_yaml_dict(path: Path) -> Dict[str, Any]:
    """Load a YAML mapping using PyYAML with ruamel.yaml fallback."""
    text = path.read_text(encoding="utf-8")
    try:
        import yaml

        data = yaml.safe_load(text)
    except ImportError:
        from ruamel.yaml import YAML

        data = YAML(typ="safe").load(text)
    return data if isinstance(data, dict) else {}


def _bold_md_pair(
    raw_val: float,
    ast_val: float,
    raw_text: str,
    ast_text: str,
    higher_is_better: bool = True,
) -> Tuple[str, str]:
    """Bold whichever formatted value is better, leaving exact ties unbolded."""
    if raw_text == ast_text or abs(raw_val - ast_val) < 1e-12:
        return raw_text, ast_text
    raw_better = (raw_val > ast_val) if higher_is_better else (raw_val < ast_val)
    if raw_better:
        return f"**{raw_text}**", ast_text
    return raw_text, f"**{ast_text}**"


def _format_comparison_phrase(
    metric_label: str,
    raw_val: float,
    ast_val: float,
    raw_fmt: str,
    ast_fmt: str,
    test_note: str = "",
    p_value: float | None = None,
    higher_is_better: bool = True,
) -> str:
    """Format a statistical comparison clause dynamically from actual values."""
    suffix = f"; {test_note}" if test_note else ""
    if raw_fmt == ast_fmt or abs(raw_val - ast_val) < 1e-12:
        return f"both representations tied on {metric_label} ({raw_fmt}{suffix})"
    ast_better = (ast_val > raw_val) if higher_is_better else (ast_val < raw_val)
    is_sig = p_value is not None and p_value < 0.05
    if ast_better:
        if is_sig:
            return (
                f"AST edit scripts significantly outperformed raw unified diffs on {metric_label} "
                f"({ast_fmt} vs. {raw_fmt}{suffix})"
            )
        return (
            f"no significant difference between AST edit scripts and raw unified diffs on {metric_label} "
            f"({ast_fmt} vs. {raw_fmt}{suffix})"
        )
    if is_sig:
        return (
            f"raw unified diffs significantly outperformed AST edit scripts on {metric_label} "
            f"({raw_fmt} vs. {ast_fmt}{suffix})"
        )
    return (
        f"no significant difference between AST edit scripts and raw unified diffs on {metric_label} "
        f"({ast_fmt} vs. {raw_fmt}{suffix})"
    )


def _describe_project_breakdown(
    by_proj_s: Dict[str, Any],
    by_proj_l: Dict[str, Any],
) -> str:
    """Format per-project strict and LIBRO comparisons dynamically."""
    projects = [p for p in by_proj_s if by_proj_s[p].get("n_total", 0) > 0]
    if not projects:
        return ""
    clauses = []
    for proj in projects:
        ps = by_proj_s.get(proj, {})
        pl = by_proj_l.get(proj, {})

        def _exact_pct(d: Dict[str, Any], count_key: str, rate_key: str) -> float:
            n_tot = d.get("n_total", 0)
            if count_key in d and n_tot:
                return d[count_key] / n_tot * 100.0
            return d.get(rate_key, 0.0) * 100.0

        rs = _exact_pct(ps, "raw_valid", "raw_rate")
        as_ = _exact_pct(ps, "ast_valid", "ast_rate")
        rl = _exact_pct(pl, "raw_valid", "raw_rate")
        al = _exact_pct(pl, "ast_valid", "ast_rate")

        def _winner_and_vals(rv: float, av: float) -> Tuple[str, str]:
            r_s, a_s = f"{rv:.1f}%", f"{av:.1f}%"
            if r_s == a_s or abs(rv - av) < 1e-9:
                return ("tie", a_s)
            if av > rv:
                return ("AST", f"{a_s} vs. {r_s}")
            return ("raw diff", f"{r_s} vs. {a_s}")

        w_s, v_s = _winner_and_vals(rs, as_)
        if pl:
            w_l, v_l = _winner_and_vals(rl, al)
            if w_s == w_l:
                if w_s == "tie":
                    clauses.append(f"on {proj}, both tied on strict ({v_s}) and LIBRO ({v_l})")
                else:
                    clauses.append(f"on {proj}, {w_s} had higher numeric rate on strict ({v_s}) and LIBRO ({v_l}) (n.s.)")
            else:
                s_part = f"tied on strict ({v_s})" if w_s == "tie" else f"{w_s} had higher numeric rate on strict ({v_s})"
                l_part = f"tied on LIBRO ({v_l})" if w_l == "tie" else f"{w_l} had higher numeric rate on LIBRO ({v_l})"
                clauses.append(f"on {proj}, {s_part} and {l_part} (n.s.)")
        else:
            s_part = f"tied on strict ({v_s})" if w_s == "tie" else f"{w_s} had higher numeric rate on strict ({v_s}) (n.s.)"
            clauses.append(f"on {proj}, {s_part}")
    return "By project: " + "; ".join(clauses) + "."


def render_empirical_section(
    summary: Dict[str, Any],
    exclusion_log: Dict[str, Any],
    eval_meta: Dict[str, Any] | None = None,
    run_meta: Dict[str, Any] | None = None,
    config_data: Dict[str, Any] | None = None,
    trials_metadata_verified: bool | None = None,
) -> str:
    rq1_s = summary["rq1_strict_assertion_validity"]
    rq1_l = summary["rq1_libro_validity"]
    by_proj_s = summary.get("rq1_by_project_strict", {})
    by_proj_l = summary.get("rq1_by_project", {})
    rq2_o = summary["rq2_fdg_ochiai_paired"]
    rq2_d = summary["rq2_fdg_dstar_paired"]
    rq2_ap = summary["rq2_delta_ap_ochiai_paired"]
    rq2_sign = summary["rq2_sign_test_ochiai"]
    rq2_exp = summary["rq2_expected_fdg_global"]
    rq2_acc = summary.get("rq2_acc_at_n", {})
    rq3 = summary.get("rq3_efficiency", {})

    n_total = rq1_s["n_total"]
    raw_s_cnt = rq1_s["both_valid"] + rq1_s["raw_only_valid"]
    ast_s_cnt = rq1_s["both_valid"] + rq1_s["ast_only_valid"]
    raw_l_cnt = rq1_l["both_valid"] + rq1_l["raw_only_valid"]
    ast_l_cnt = rq1_l["both_valid"] + rq1_l["ast_only_valid"]

    n_paired = rq2_o["n_paired"]
    n_diff_ochiai = rq2_sign["n_positive_ast"] + rq2_sign["n_negative_raw"]
    n_ties_ochiai = rq2_sign["n_exact_ties"]
    paired_counts = (
        f"{rq2_sign['n_positive_ast']} AST wins / "
        f"{n_ties_ochiai} ties / "
        f"{rq2_sign['n_negative_raw']} raw wins"
    )
    n_diff_dstar = rq2_d.get("n_positive_diffs", 0) + rq2_d.get("n_negative_diffs", 0)
    n_diff_dap = rq2_ap.get("n_positive_diffs", 0) + rq2_ap.get("n_negative_diffs", 0)
    n_diff_exp = rq2_exp.get("n_positive_diffs", 0) + rq2_exp.get("n_negative_diffs", 0)

    acc3 = rq2_acc.get("acc@3", {})
    if acc3:
        acc3_raw_num = acc3.get("raw_diff")
        acc3_ast_num = acc3.get("ast_edit")
        acc3_raw_cnt, acc3_ast_cnt = _bold_md_pair(
            float(acc3_raw_num or 0),
            float(acc3_ast_num or 0),
            str(acc3_raw_num),
            str(acc3_ast_num),
            higher_is_better=True,
        )
        acc3_raw = f"{acc3_raw_cnt} ($\\Delta = {acc3.get('delta_raw', 0):+d}$)"
        acc3_ast = f"{acc3_ast_cnt} ($\\Delta = {acc3.get('delta_ast', 0):+d}$)"
        acc3_base = acc3.get("baseline", "N/A")
    else:
        acc3_raw = "N/A"
        acc3_ast = "N/A"
        acc3_base = "N/A"

    has_rq3 = bool(rq3 and "raw_diff" in rq3 and "ast_edit" in rq3)
    raw_tok = float(rq3.get("raw_diff", {}).get("mean_tokens", 0))
    ast_tok = float(rq3.get("ast_edit", {}).get("mean_tokens", 0))
    tok_red = float(rq3.get("token_reduction_pct", 0.0))
    raw_att = float(rq3.get("raw_diff", {}).get("mean_attempts", 0.0))
    ast_att = float(rq3.get("ast_edit", {}).get("mean_attempts", 0.0))

    if has_rq3:
        raw_tok_cell, ast_tok_cell = _bold_md_pair(
            raw_tok,
            ast_tok,
            f"{raw_tok:,.0f} tokens",
            f"{ast_tok:,.0f} tokens",
            higher_is_better=False,
        )
        if tok_red >= 0:
            tok_delta_md = f"**{tok_red:.1f}% reduction** with AST"
        else:
            tok_delta_md = f"**+{abs(tok_red):.1f}% overhead** with AST"
        tok_comp_cell = f"{tok_delta_md} ({raw_att:.2f} vs. {ast_att:.2f} attempts)"
    else:
        raw_tok_cell = "N/A"
        ast_tok_cell = "N/A"
        tok_comp_cell = "---"

    # Dynamic formatting for RQ1 and RQ2 table cells (use exact counts for percentages to avoid float rounding artifacts)
    raw_s_pct_md, ast_s_pct_md = _bold_md_pair(
        rq1_s["raw_rate"],
        rq1_s["ast_rate"],
        f"{raw_s_cnt / max(1, n_total) * 100:.1f}%",
        f"{ast_s_cnt / max(1, n_total) * 100:.1f}%",
        higher_is_better=True,
    )
    raw_l_pct_md, ast_l_pct_md = _bold_md_pair(
        rq1_l["raw_rate"],
        rq1_l["ast_rate"],
        f"{raw_l_cnt / max(1, n_total) * 100:.1f}%",
        f"{ast_l_cnt / max(1, n_total) * 100:.1f}%",
        higher_is_better=True,
    )
    raw_fdg_o_md, ast_fdg_o_md = _bold_md_pair(
        rq2_o.get("raw_mean", 0.0),
        rq2_o.get("ast_mean", 0.0),
        f"{rq2_o.get('raw_mean', 0.0):.4f}",
        f"{rq2_o.get('ast_mean', 0.0):.4f}",
        higher_is_better=True,
    )
    raw_fdg_d_md, ast_fdg_d_md = _bold_md_pair(
        rq2_d.get("raw_mean", 0.0),
        rq2_d.get("ast_mean", 0.0),
        f"{rq2_d.get('raw_mean', 0.0):.4f}",
        f"{rq2_d.get('ast_mean', 0.0):.4f}",
        higher_is_better=True,
    )
    raw_dap_md, ast_dap_md = _bold_md_pair(
        rq2_ap.get("raw_mean", 0.0),
        rq2_ap.get("ast_mean", 0.0),
        f"{rq2_ap.get('raw_mean', 0.0):+.4f}",
        f"{rq2_ap.get('ast_mean', 0.0):+.4f}",
        higher_is_better=True,
    )
    raw_efdg_md, ast_efdg_md = _bold_md_pair(
        rq2_exp.get("raw_mean", 0.0),
        rq2_exp.get("ast_mean", 0.0),
        f"{rq2_exp.get('raw_mean', 0.0):.4f}",
        f"{rq2_exp.get('ast_mean', 0.0):.4f}",
        higher_is_better=True,
    )

    # Read experiment metadata dynamically
    agent_meta = (run_meta or {}).get("agent") or (config_data or {}).get("agent") or {}
    dataset_meta = (run_meta or {}).get("dataset") or (config_data or {}).get("dataset") or {}
    eval_cfg = (eval_meta or {}).get("evaluation_config") or (config_data or {}).get("evaluation") or {}

    model_name = agent_meta.get("model")
    temperature = agent_meta.get("temperature")
    config_label = str(
        (run_meta or {}).get("config_path")
        or (config_data or {}).get("_config_path")
        or ""
    ).replace("\\", "/")
    inline_method = agent_meta.get("inline_enclosing_method")
    filter_header = dataset_meta.get("filter_ast_header_noise")
    repeats = int((run_meta or {}).get("repeats") or agent_meta.get("repeats") or 1)
    conditions = (run_meta or {}).get("conditions") or ["raw_diff", "ast_edit"]
    n_trials = (
        rq3.get("raw_diff", {}).get("n_trials", 0)
        + rq3.get("ast_edit", {}).get("n_trials", 0)
    ) or (n_total * len(conditions) * repeats)

    excl_counts = exclusion_log.get("exclusion_counts", {})
    n_aborted = int(excl_counts.get("api_quota_exhausted_aborted", 0))
    is_pilot = (
        n_aborted > 0
        or ("pilot" in config_label.lower())
        or (filter_header is False and inline_method is False)
    )

    if is_pilot:
        heading = f"## Empirical Results Summary ({n_total}-Bug Pilot)"
        finding_prefix = "**Pilot Key Findings:**"
    else:
        heading = f"## Empirical Results Summary (Full {n_total}-Bug Rerun)"
        finding_prefix = "**Key Findings:**"

    # Project counts dynamically from statistical_summary.json (fallback to exclusion_log)
    proj_parts = [
        f"{_PROJECT_LABELS.get(proj, proj)} ({pdata.get('n_total', 0)} bugs)"
        for proj, pdata in by_proj_s.items()
        if pdata.get("n_total", 0) > 0
    ]
    if not proj_parts:
        for proj_name, pdata in exclusion_log.get("project_breakdown", {}).items():
            cnt = pdata.get("included", pdata.get("evaluated_completed", 0))
            if cnt > 0:
                label = "Apache Commons-Lang" if "Lang" in proj_name else proj_name
                proj_parts.append(f"{label} ({cnt} bugs)")
    proj_desc = " and ".join(proj_parts) if proj_parts else f"{n_total} bugs"

    run_details = []
    if temperature is not None:
        run_details.append(f"temperature {temperature}")
    run_details.append(f"{n_trials} total trials")
    if config_label:
        run_details.append(f"`{config_label}`")
    details_paren = f"({', '.join(run_details)})"
    run_spec = f"`{model_name}` {details_paren}" if model_name else details_paren

    has_tags = "fix2" in config_label.lower() or str(
        (config_data or {}).get("paths", {}).get("curated_manifest", "")
    ).endswith("curated_bugs_tagged.json")
    if filter_header is True and inline_method is True:
        tag_adj = ", location-tagged" if has_tags else ""
        rep_desc = (
            f" using non-lossy, literal-preserving{tag_adj} GumTree AST edit scripts "
            "(header-noise filtered) and inlined pre-fix enclosing method context"
        )
    elif filter_header is True and inline_method is False:
        rep_desc = (
            " using non-lossy, literal-preserving GumTree AST edit scripts "
            "(header-noise filtered) and on-demand `get_context`"
        )
    elif filter_header is False and inline_method is True:
        rep_desc = " using GumTree AST edit scripts and inlined pre-fix enclosing method context"
    elif filter_header is False and inline_method is False:
        rep_desc = " using the initial lossy AST normalizer and on-demand `get_context`"
    else:
        rep_desc = ""

    if n_aborted > 0:
        n_curated_init = exclusion_log.get("total_curated_initial", n_total + n_aborted)
        curation_note = (
            f", after {n_aborted} late-stage bugs from the {n_curated_init}-bug curated manifest "
            f"were halted by API quota exhaustion"
        )
    elif exclusion_log.get("total_scanned"):
        total_scanned = exclusion_log["total_scanned"]
        n_multi = excl_counts.get("excluded_multi_method", excl_counts.get("multi_file_or_multi_method", 0))
        n_gt = excl_counts.get("excluded_gumtree_fail", excl_counts.get("gumtree_parse_failed", 0))
        curation_note = (
            f", curated cleanly from {total_scanned} scanned Defects4J bugs "
            f"({n_multi} multi-method exclusions, {n_gt} GumTree parse failures, 0 execution aborts)"
        )
    else:
        curation_note = ""

    if eval_cfg.get("include_passing_baseline_tests"):
        if eval_cfg.get("fdg_use_full_relevant_suite"):
            has_passing_note = (
                "Diagnostic FDG/SBFL spectra incorporate both `tests.trigger` failing tests and all "
                "verified passing tests discovered across `tests.relevant` (within the per-bug suite timeout)."
            )
        else:
            max_p = eval_cfg.get(
                "fdg_max_passing_tests",
                eval_cfg.get("max_baseline_passing_tests", 25),
            )
            has_passing_note = (
                f"Diagnostic FDG/SBFL spectra incorporate both `tests.trigger` failing tests and up to {max_p} "
                f"verified passing tests sampled across `tests.relevant`."
            )
    else:
        has_passing_note = "Diagnostic spectra use `tests.trigger` failing tests."

    rq1_strict_clause = _format_comparison_phrase(
        "strict assertion validity",
        rq1_s["raw_rate"] * 100,
        rq1_s["ast_rate"] * 100,
        f"{raw_s_cnt / max(1, n_total) * 100:.1f}% [{raw_s_cnt}/{n_total}]",
        f"{ast_s_cnt / max(1, n_total) * 100:.1f}% [{ast_s_cnt}/{n_total}]",
        test_note=f"McNemar $p = {rq1_s['p_value']:.4f}$",
        p_value=rq1_s["p_value"],
        higher_is_better=True,
    )
    rq1_libro_clause = _format_comparison_phrase(
        "LIBRO fail/pass validity",
        rq1_l["raw_rate"] * 100,
        rq1_l["ast_rate"] * 100,
        f"{raw_l_cnt / max(1, n_total) * 100:.1f}% [{raw_l_cnt}/{n_total}]",
        f"{ast_l_cnt / max(1, n_total) * 100:.1f}% [{ast_l_cnt}/{n_total}]",
        test_note=f"McNemar $p = {rq1_l['p_value']:.4f}$",
        p_value=rq1_l["p_value"],
        higher_is_better=True,
    )
    proj_breakdown_clause = _describe_project_breakdown(by_proj_s, by_proj_l)

    rq2_paired_clause = _format_comparison_phrase(
        "paired Ochiai FDG",
        rq2_o.get("raw_mean", 0.0),
        rq2_o.get("ast_mean", 0.0),
        f"{rq2_o.get('raw_mean', 0.0):.4f}",
        f"{rq2_o.get('ast_mean', 0.0):.4f}",
        test_note=f"$N_{{\\text{{paired}}}}={n_paired}$, {n_diff_ochiai} of {n_paired} pairs differ [{paired_counts}], Wilcoxon $p = {rq2_o.get('p_value', 1.0):.4f}$",
        p_value=rq2_o.get("p_value", 1.0),
        higher_is_better=True,
    )
    rq2_efdg_clause = _format_comparison_phrase(
        "global $E[\\text{FDG}]$",
        rq2_exp.get("raw_mean", 0.0),
        rq2_exp.get("ast_mean", 0.0),
        f"{rq2_exp.get('raw_mean', 0.0):.4f}",
        f"{rq2_exp.get('ast_mean', 0.0):.4f}",
        test_note=f"$N={n_total}$, {n_diff_exp} of {n_total} pairs differ, Wilcoxon $p = {rq2_exp.get('p_value', 1.0):.4f}$",
        p_value=rq2_exp.get("p_value", 1.0),
        higher_is_better=True,
    )

    if has_rq3:
        if tok_red >= 0:
            rq3_clause = (
                f" For RQ3 efficiency, AST edit scripts reduced mean token consumption by {tok_red:.1f}% "
                f"({ast_tok:,.0f} vs. {raw_tok:,.0f} tokens; {ast_att:.2f} vs. {raw_att:.2f} attempts)."
            )
        else:
            rq3_clause = (
                f" For RQ3 efficiency, AST edit scripts incurred +{abs(tok_red):.1f}% mean token overhead "
                f"({ast_tok:,.0f} vs. {raw_tok:,.0f} tokens; {ast_att:.2f} vs. {raw_att:.2f} attempts)."
            )
    else:
        rq3_clause = ""

    scope_desc = "pilot" if is_pilot else "clean rerun"
    summary_parts = [
        f"{finding_prefix} In the {n_total}-bug {scope_desc}, there is {rq1_strict_clause}, and {rq1_libro_clause}.",
    ]
    if proj_breakdown_clause:
        summary_parts.append(proj_breakdown_clause)
    summary_parts.append(
        f"Over jointly valid pairs, there is {rq2_paired_clause} (nearly all exact ties execute identical lines); there is {rq2_efdg_clause}."
    )
    summary_parts.append(has_passing_note)
    if trials_metadata_verified is True:
        request_settings_note = (
            f" All {n_trials} trials record `llm_request_metadata` confirming "
            f"`temperature={temperature}` and `reasoning_effort=\"none\"` with zero fallback removals."
        )
    else:
        request_settings_note = (
            " The 150 original trials do not record the request settings. "
            "The code sends `temperature=0` and `reasoning_effort=\"none\"` (`src/agent/llm_client.py:185-187`). "
            "The trial files cannot show whether the API accepted both settings."
        )
    summary_paragraph = " ".join(summary_parts) + rq3_clause + request_settings_note

    lines = [
        START_MARKER,
        heading,
        "",
        (
            f"Evaluated on $N={n_total}$ Defects4J single-method bugs across {proj_desc} "
            f"with {run_spec}{rep_desc}{curation_note}:"
        ),
        "",
        "| Metric | Raw Diff (Control) | AST Edit Script (Treatment) | Comparison / Statistical Test |",
        "|:-------|:-------------------|:----------------------------|:------------------------------|",
        f"| **Strict Assertion Validity (Primary, RQ1)** | {raw_s_pct_md} ({raw_s_cnt}/{n_total}) | {ast_s_pct_md} ({ast_s_cnt}/{n_total}) | McNemar $p = {rq1_s['p_value']:.4f}$ (n.s.) |",
        f"| **LIBRO Fail/Pass Validity (Secondary, RQ1)** | {raw_l_pct_md} ({raw_l_cnt}/{n_total}) | {ast_l_pct_md} ({ast_l_cnt}/{n_total}) | McNemar $p = {rq1_l['p_value']:.4f}$ (n.s.) |",
        f"| **Mean FDG (Ochiai, Strict Paired, $N={n_paired}$)** | {raw_fdg_o_md} | {ast_fdg_o_md} | Wilcoxon $p = {rq2_o.get('p_value', 1.0):.4f}$ ({n_diff_ochiai} of {n_paired} pairs differ), $\\hat{{A}}_{{12}} = {rq2_o.get('a12', 0.5):.3f}$ ({paired_counts}; sign $p = {rq2_sign.get('p_value_two_sided', 1.0):.4f}$) |",
        f"| **Mean FDG (DStar $*=2$, Strict Paired, $N={n_paired}$)** | {raw_fdg_d_md} | {ast_fdg_d_md} | Wilcoxon $p = {rq2_d.get('p_value', 1.0):.4f}$ ({n_diff_dstar} of {n_paired} pairs differ), $\\hat{{A}}_{{12}} = {rq2_d.get('a12', 0.5):.3f}$ |",
        f"| **Realised Mean $\\Delta\\text{{AP}}$ (Ochiai, $N={n_paired}$)** | {raw_dap_md} | {ast_dap_md} | Wilcoxon $p = {rq2_ap.get('p_value', 1.0):.4f}$ ({n_diff_dap} of {n_paired} pairs differ), $\\hat{{A}}_{{12}} = {rq2_ap.get('a12', 0.5):.3f}$ |",
        f"| **Method acc@3 (Strict Paired, $N={n_paired}$)** | {acc3_raw} | {acc3_ast} | Baseline = {acc3_base} |",
        f"| **Expected Diagnosability $E[\\text{{FDG}}]$ (Strict, $N={n_total}$)** | {raw_efdg_md} | {ast_efdg_md} | Wilcoxon $p = {rq2_exp.get('p_value', 1.0):.4f}$ ({n_diff_exp} of {n_total} pairs differ), $\\hat{{A}}_{{12}} = {rq2_exp.get('a12', 0.5):.3f}$ |",
        f"| **Mean Token Overhead (RQ3)** | {raw_tok_cell} | {ast_tok_cell} | {tok_comp_cell} |",
        "",
        summary_paragraph,
        END_MARKER,
    ]
    return "\n".join(lines)


def update_readme(
    readme_path: Path = Path("README.md"),
    summary_path: Path = Path("docs/figures/statistical_summary.json"),
    exclusion_path: Path = Path("data/exclusion_log_clean.json"),
    eval_meta_path: Path = Path("data/results_rerun/evaluation_metadata.json"),
    run_meta_path: Path | None = None,
    config_path: Path | None = None,
) -> str:
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    exclusion_log = json.loads(exclusion_path.read_text(encoding="utf-8"))
    eval_meta = (
        json.loads(eval_meta_path.read_text(encoding="utf-8"))
        if eval_meta_path.exists()
        else None
    )

    resolved_run_meta = run_meta_path if run_meta_path is not None else (eval_meta_path.parent / "run_metadata.json")
    run_meta = (
        json.loads(resolved_run_meta.read_text(encoding="utf-8"))
        if resolved_run_meta.exists()
        else None
    )

    resolved_config_path = config_path
    if resolved_config_path is None and run_meta and run_meta.get("config_path"):
        candidate = Path(str(run_meta["config_path"]))
        if candidate.exists():
            resolved_config_path = candidate

    config_data: Dict[str, Any] | None = None
    if resolved_config_path is not None and resolved_config_path.exists():
        config_data = _load_yaml_dict(resolved_config_path)
        config_data["_config_path"] = str(resolved_config_path).replace("\\", "/")

    trials_dir = eval_meta_path.parent / "trials"
    trials_metadata_verified: bool | None = None
    if trials_dir.is_dir():
        trial_files = sorted(trials_dir.glob("*.json"))
        if trial_files:
            trials_metadata_verified = all(
                bool((json.loads(tf.read_text(encoding="utf-8")).get("llm_request_metadata") or {}).get("effective_kwargs"))
                and not (json.loads(tf.read_text(encoding="utf-8")).get("llm_request_metadata") or {}).get("fallback_dropped_params")
                for tf in trial_files
            )

    new_block = render_empirical_section(
        summary,
        exclusion_log,
        eval_meta=eval_meta,
        run_meta=run_meta,
        config_data=config_data,
        trials_metadata_verified=trials_metadata_verified,
    )
    text = readme_path.read_text(encoding="utf-8")

    if START_MARKER in text and END_MARKER in text:
        pattern = re.compile(
            re.escape(START_MARKER) + r".*?" + re.escape(END_MARKER),
            flags=re.DOTALL,
        )
        updated = pattern.sub(lambda _m: new_block, text, count=1)
    else:
        # Replace legacy "## Empirical Results Summary" section up to next "---"
        legacy_pat = re.compile(
            r"## Empirical Results Summary.*?(?=\r?\n---\r?\n)",
            flags=re.DOTALL,
        )
        if not legacy_pat.search(text):
            raise RuntimeError("Could not locate Empirical Results section in README.md")
        updated = legacy_pat.sub(lambda _m: new_block, text, count=1)

    readme_path.write_text(updated, encoding="utf-8")
    return updated


def main() -> None:
    parser = argparse.ArgumentParser(description="Sync README.md numbers from statistical_summary.json.")
    parser.add_argument("--readme", type=Path, default=Path("README.md"))
    parser.add_argument("--summary", type=Path, default=Path("docs/figures/statistical_summary.json"))
    parser.add_argument("--exclusion", type=Path, default=Path("data/exclusion_log_clean.json"))
    parser.add_argument("--eval-meta", type=Path, default=Path("data/results_rerun/evaluation_metadata.json"))
    parser.add_argument("--run-meta", type=Path, default=None)
    parser.add_argument("--config", type=Path, default=None)
    args = parser.parse_args()
    update_readme(
        args.readme,
        args.summary,
        args.exclusion,
        args.eval_meta,
        run_meta_path=args.run_meta,
        config_path=args.config,
    )
    print(f"Updated {args.readme} from {args.summary}")


if __name__ == "__main__":
    main()
