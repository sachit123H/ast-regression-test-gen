"""Build the pure single-method rerun dataset (`data/curated_bugs_clean.json`)
and dynamically computed exclusion log (`data/exclusion_log_clean.json`).
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional


def _query_d4j_available_counts(d4j_bin: str = "defects4j") -> Optional[Dict[str, int]]:
    """Query active bug counts from `defects4j bids` if defects4j is on PATH."""
    if not shutil.which(d4j_bin):
        return None
    counts: Dict[str, int] = {}
    for proj in ("Lang", "Math"):
        proc = subprocess.run(
            [d4j_bin, "bids", "-p", proj],
            capture_output=True,
            text=True,
            timeout=60,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"{d4j_bin} bids -p {proj} failed: {proc.stderr.strip()}")
        counts[proj] = len([ln for ln in proc.stdout.splitlines() if ln.strip().isdigit()])
    counts["total"] = counts["Lang"] + counts["Math"]
    return counts


def build_clean_dataset(
    input_manifest_path: Path = Path("data/curated_bugs_80.json"),
    input_exclusion_path: Path = Path("data/exclusion_log_80.json"),
    output_manifest_path: Path = Path("data/curated_bugs_clean.json"),
    output_exclusion_path: Path = Path("data/exclusion_log_clean.json"),
) -> Dict[str, Any]:
    raw_bugs: List[Dict[str, Any]] = json.loads(
        input_manifest_path.read_text(encoding="utf-8")
    )
    base_excl: Dict[str, Any] = json.loads(
        input_exclusion_path.read_text(encoding="utf-8")
    )

    curated_clean: List[Dict[str, Any]] = []
    newly_excluded_multi_method: List[Dict[str, str]] = []

    for bug in raw_bugs:
        if bug.get("is_single_method_fix") is True:
            curated_clean.append(bug)
        else:
            newly_excluded_multi_method.append(
                {
                    "bug_key": bug["bug_key"],
                    "project": bug["project"],
                    "reason": "multi_method_fix",
                }
            )

    # Compute per-project counts dynamically from the filtered list + prior scan log
    base_pb = base_excl.get("project_breakdown", {})
    lang_included = sum(1 for b in curated_clean if b["project"] == "Lang")
    math_included = sum(1 for b in curated_clean if b["project"] == "Math")
    lang_new_excl = sum(1 for e in newly_excluded_multi_method if e["project"] == "Lang")
    math_new_excl = sum(1 for e in newly_excluded_multi_method if e["project"] == "Math")

    lang_scanned = int(base_pb.get("Commons-Lang", {}).get("scanned", 0))
    math_scanned = int(base_pb.get("Commons-Math", {}).get("scanned", 0))
    lang_gumtree_fail = int(base_pb.get("Commons-Lang", {}).get("gumtree_failed", 0))
    math_gumtree_fail = int(base_pb.get("Commons-Math", {}).get("gumtree_failed", 0))
    lang_multi_method = int(base_pb.get("Commons-Lang", {}).get("multi_method", 0)) + lang_new_excl
    math_multi_method = int(base_pb.get("Commons-Math", {}).get("multi_method", 0)) + math_new_excl

    base_counts = base_excl.get("exclusion_counts", {})
    excluded_build_fail = int(base_counts.get("checkout_or_build_failed", 0))
    excluded_gumtree_fail = int(base_counts.get("gumtree_parse_failed", 0))
    excluded_other = int(base_counts.get("no_triggering_tests", 0))
    excluded_multi_method = int(base_counts.get("multi_file_or_multi_method", 0)) + len(
        newly_excluded_multi_method
    )

    total_scanned = lang_scanned + math_scanned
    exclusion_counts = {
        "excluded_build_fail": excluded_build_fail,
        "excluded_multi_method": excluded_multi_method,
        "excluded_gumtree_fail": excluded_gumtree_fail,
        "excluded_other": excluded_other,
    }

    lang_ids = [int(b["bug_id"]) for b in curated_clean if b["project"] == "Lang"]
    math_ids = [int(b["bug_id"]) for b in curated_clean if b["project"] == "Math"]

    live_counts = _query_d4j_available_counts()
    if live_counts is not None:
        avail_counts = live_counts
        counts_source = "defects4j_bids"
    else:
        avail_counts = {"Lang": 65, "Math": 106, "total": 171}
        counts_source = "derived_from_curated_80_pending_d4j_verify"

    exclusion_log = {
        "source": counts_source,
        "total_available_in_d4j": avail_counts,
        "scan_range": {
            "Lang": f"1..{max(lang_ids) if lang_ids else 0}",
            "Math": f"1..{max(math_ids) if math_ids else 0}",
        },
        "total_scanned": total_scanned,
        "included": len(curated_clean),
        "localized_filter_relaxed": False,
        "single_method_filter_method": "regex_method_span_bounds",
        "exclusion_counts": exclusion_counts,
        "project_breakdown": {
            "Commons-Lang": {
                "available_in_d4j": avail_counts["Lang"],
                "scanned": lang_scanned,
                "included": lang_included,
                "excluded_multi_method": lang_multi_method,
                "excluded_gumtree_fail": lang_gumtree_fail,
                "excluded_build_fail": 0,
            },
            "Commons-Math": {
                "available_in_d4j": avail_counts["Math"],
                "scanned": math_scanned,
                "included": math_included,
                "excluded_multi_method": math_multi_method,
                "excluded_gumtree_fail": math_gumtree_fail,
                "excluded_build_fail": 0,
            },
        },
        "newly_excluded_multi_method_bugs": newly_excluded_multi_method,
        "gumtree_parse_failed_bugs": base_excl.get("gumtree_parse_failed_bugs", []),
    }

    output_manifest_path.write_text(
        json.dumps(curated_clean, indent=2), encoding="utf-8"
    )
    output_exclusion_path.write_text(
        json.dumps(exclusion_log, indent=2), encoding="utf-8"
    )
    return exclusion_log


if __name__ == "__main__":
    summary = build_clean_dataset()
    print(
        f"Clean dataset built: included={summary['included']}, "
        f"total_scanned={summary['total_scanned']}, "
        f"exclusion_counts={summary['exclusion_counts']}"
    )
