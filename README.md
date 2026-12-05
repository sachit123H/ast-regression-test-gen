# Post-Fix Bug-Reproducing Test Generation: AST Edit Scripts vs. Raw Diffs

> **CS.91000 Graduation Research**  
> **Author:** Sachit Varshney (20220859)  
> **Advisor:** Prof. Dr. Shin Yoo (COINSE Lab, School of Computing, KAIST)  
> **Date:** Fall 2026

*A graduation research project investigating whether providing an LLM-based test generation agent with structural Abstract Syntax Tree (AST) edit scripts (generated via GumTree) improves the quality of generated bug-reproducing tests compared to standard raw line diffs.*

---

## Overview

When a developer fixes a bug without writing a corresponding bug-reproducing test (BRT), the fix goes into production unguarded — a BRT must still be backfilled into the regression suite. This project asks: **does the structural representation of a bug-fixing commit affect the quality of an LLM-generated BRT?**

Three realistic post-fix use cases motivate this work:
1. **Time-pressured hotfixes** deployed without a BRT under tight deadlines.
2. **External contributor PRs** where the author lacks test-framework knowledge.
3. **Edge-case expansion** beyond a minimal symptom test.

We construct two conditions differing **only** in the change representation:
- **Control (`raw_diff`):** Standard unified `git diff` output.
- **Treatment (`ast_edit`):** Normalized GumTree AST edit script (Insert, Delete, Update, Move operations on syntax-tree nodes).

All other experimental factors — the agent prompt, tool schemas, feedback signals, retry budget, and stopping criterion — are held **byte-for-byte identical** across both conditions.

---

## Research Questions

- **RQ1 (Validity Rate):** Does providing a normalized AST edit script instead of a raw diff improve the agent's ability to generate a valid bug-reproducing test (satisfying the differential execution oracle)?
- **RQ2 (Diagnostic Quality):** To what extent does AST-level change context improve the Fault Diagnosability Gain (FDG) of the generated test compared to the raw-diff baseline over jointly valid cases?
- **RQ3 (Efficiency & Dynamics):** How do textual versus structural change representations affect prompt token overhead and retry convergence dynamics?

---

## Repository Structure

```text
ast-regression-test-gen/
├── PROPOSAL.md              # Full research proposal text
├── README.md                # Project overview and documentation
├── Dockerfile               # Reproducible Docker environment (Ubuntu 22.04 + Java 8/17 + Defects4J + GumTree + Python 3.11)
├── Makefile                 # Convenience targets: test, curate, verify-isolation, pilot, run-all, evaluate, analyze
├── pyproject.toml           # Python project metadata
├── requirements.txt         # Python dependencies
├── configs/
│   ├── pilot_65.yaml          # Initial 65-bug pilot config
│   ├── experiment.yaml        # 75-bug clean rerun config (Audit-1 baseline & harness fixes)
│   └── experiment_fix2.yaml   # Final Fix Plan 2 config (pre-fix AST location tags)
├── data/                      # Dataset artifacts (curated_bugs*.json, exclusion_log*.json, results_fix2/)
├── docs/
│   ├── figures/               # Active LaTeX tables & 300-DPI plots (synced from figures_fix2/)
│   ├── figures_fix2/          # Fix Plan 2 tables, plots, and statistical_summary.json
│   └── thesis/                # Complete graduation research thesis (thesis.tex, references.bib, thesis.pdf)
├── scripts/
│   ├── audit_normalizer_80.py   # Verifies patched GumTree normalizer across all 80 curated bugs
│   ├── audit_valid_tests.py     # Audits all generated valid tests and flags degenerate helpers
│   ├── build_curated_80.py      # Builds 80-bug rerun manifest with patched AST + inlined methods
│   ├── run_experiment.py        # Main CLI runner for Control + Treatment trials (supports --repeats)
│   ├── update_readme_stats.py   # Auto-generates README empirical summary from statistical_summary.json
│   └── verify_isolation.py      # Automated isolation & leakage audit
├── src/
│   ├── config.py            # Typed configuration loader
│   ├── agent/
│   │   ├── llm_client.py    # Provider-agnostic LLM client (OpenAI, Anthropic, OpenAI-compatible)
│   │   ├── loop.py          # Closed 5-retry agentic BRT generation loop
│   │   └── prompts.py       # Identical prompt templates with change representation switch
│   ├── ast_diff/
│   │   ├── gumtree_normalizer.py  # GumTree AST extraction, normalization, and raw diff baseline
│   │   └── hyrep.py               # HyRep-BRT hybrid representation engine (lexical diff + AST node tags)
│   ├── dataset/
│   │   ├── defects4j_curate.py    # 3-filter Defects4J curation with exclusion audit
│   │   └── multi_swe_bench.py     # Multi-SWE-bench exploratory adapter prototype
│   ├── evaluation/
│   │   ├── oracle.py              # Isolated differential execution oracle (Sec. 4.5)
│   │   ├── cobertura_parser.py    # Cobertura XML line/method coverage parser
│   │   ├── sbfl.py                # Ochiai + DStar(*=2) SBFL, ranking, acc@n, mAP
│   │   ├── fdg.py                 # Exact FDG (An & Yoo ISSTA 2022) implementation
│   │   ├── pipeline.py            # End-to-end: Oracle → Cobertura Spectra → FDG/SBFL
│   │   └── stats_and_plots.py     # McNemar, Wilcoxon, Vargha-Delaney A12, LaTeX + plots
│   └── mcp/
│       ├── sandbox.py             # Hardened pre-fix sandbox with double isolation
│       └── server.py              # MCP stdio server (FastMCP) for get_context + run_test
└── tests/                         # Unit & integration tests (all pure Python, no Docker needed)
    ├── test_gumtree_normalizer.py
    ├── test_hyrep.py
    ├── test_oracle_and_cobertura.py
    ├── test_sandbox_isolation.py
    ├── test_sbfl_and_fdg.py
    └── test_stats_and_plots.py
```

---

## Quick Start

### 1. Build & Enter Docker Environment
```bash
docker build -t ast-brt-gen .
docker run -it --rm -e OPENAI_API_KEY="$OPENAI_API_KEY" -v "$(pwd):/workspace" ast-brt-gen
```

### 2. Verify Installation & Run Tests
```bash
defects4j pids && gumtree --version
make test                    # All unit tests (pure Python)
make verify-isolation        # Double isolation audit
```

### 3. Curate Defects4J Dataset
```bash
make curate                  # 3-filter curation → data/curated_bugs.json + data/exclusion_log.json
```

### 4. Run Pilot (10 bugs) → Full Experiment
```bash
make pilot                   # 10-bug pilot across both conditions
make run-all                 # Full paired benchmark (supports --resume)
```

### 5. Evaluate & Analyze
```bash
make evaluate-pilot          # Re-evaluate initial 65-bug pilot with passing+failing FDG baseline
make evaluate                # Full rerun evaluation (strict assertion primary + passing+failing FDG)
make analyze                 # Statistical tests, LaTeX tables, 300-DPI plots, and README sync
```

---

<!-- BEGIN_AUTOGEN_RESULTS -->
## Empirical Results Summary (Full 75-Bug Rerun)

Evaluated on $N=75$ Defects4J single-method bugs across Apache Commons-Lang (38 bugs) and Commons-Math (37 bugs) with `gpt-5.2` (temperature 0.0, 150 total trials, `configs/experiment_fix2.yaml`) using non-lossy, literal-preserving, location-tagged GumTree AST edit scripts (header-noise filtered) and inlined pre-fix enclosing method context, curated cleanly from 139 scanned Defects4J bugs (63 multi-method exclusions, 0 GumTree parse failures, 0 execution aborts):

| Metric | Raw Diff (Control) | AST Edit Script (Treatment) | Comparison / Statistical Test |
|:-------|:-------------------|:----------------------------|:------------------------------|
| **Strict Assertion Validity (Primary, RQ1)** | **50.7%** (38/75) | 45.3% (34/75) | McNemar $p = 0.4545$ (n.s.) |
| **LIBRO Fail/Pass Validity (Secondary, RQ1)** | **65.3%** (49/75) | 54.7% (41/75) | McNemar $p = 0.1153$ (n.s.) |
| **Mean FDG (Ochiai, Strict Paired, $N=28$)** | **0.5162** | 0.5159 | Wilcoxon $p = 0.8658$ (7 of 28 pairs differ), $\hat{A}_{12} = 0.518$ (4 AST wins / 21 ties / 3 raw wins; sign $p = 1.0000$) |
| **Mean FDG (DStar $*=2$, Strict Paired, $N=28$)** | **0.5018** | 0.5011 | Wilcoxon $p = 0.7353$ (7 of 28 pairs differ), $\hat{A}_{12} = 0.518$ |
| **Realised Mean $\Delta\text{AP}$ (Ochiai, $N=28$)** | **+0.1875** | +0.1845 | Wilcoxon $p = 0.3173$ (1 of 28 pairs differ), $\hat{A}_{12} = 0.482$ |
| **Method acc@3 (Strict Paired, $N=28$)** | **23** ($\Delta = +1$) | 22 ($\Delta = +0$) | Baseline = 22 |
| **Expected Diagnosability $E[\text{FDG}]$ (Strict, $N=75$)** | **0.2559** | 0.2335 | Wilcoxon $p = 0.4291$ (23 of 75 pairs differ), $\hat{A}_{12} = 0.480$ |
| **Mean Token Overhead (RQ3)** | **18,125 tokens** | 20,544 tokens | **+13.3% overhead** with AST (2.00 vs. 2.20 attempts) |

**Key Findings:** In the 75-bug clean rerun, there is no significant difference between AST edit scripts and raw unified diffs on strict assertion validity (45.3% [34/75] vs. 50.7% [38/75]; McNemar $p = 0.4545$), and no significant difference between AST edit scripts and raw unified diffs on LIBRO fail/pass validity (54.7% [41/75] vs. 65.3% [49/75]; McNemar $p = 0.1153$). By project: on Lang, raw diff had higher numeric rate on strict (47.4% vs. 39.5%) and LIBRO (71.1% vs. 55.3%) (n.s.); on Math, raw diff had higher numeric rate on strict (54.1% vs. 51.4%) and LIBRO (59.5% vs. 54.1%) (n.s.). Over jointly valid pairs, there is no significant difference between AST edit scripts and raw unified diffs on paired Ochiai FDG (0.5159 vs. 0.5162; $N_{\text{paired}}=28$, 7 of 28 pairs differ [4 AST wins / 21 ties / 3 raw wins], Wilcoxon $p = 0.8658$) (nearly all exact ties execute identical lines); there is no significant difference between AST edit scripts and raw unified diffs on global $E[\text{FDG}]$ (0.2335 vs. 0.2559; $N=75$, 23 of 75 pairs differ, Wilcoxon $p = 0.4291$). Diagnostic FDG/SBFL spectra incorporate both `tests.trigger` failing tests and up to 50 verified passing tests sampled across `tests.relevant`. For RQ3 efficiency, AST edit scripts incurred +13.3% mean token overhead (20,544 vs. 18,125 tokens; 2.20 vs. 2.00 attempts). All 150 trials record `llm_request_metadata` confirming `temperature=0.0` and `reasoning_effort="none"` with zero fallback removals.
<!-- END_AUTOGEN_RESULTS -->

### Audit-1 & Fix Plan 2 Reproducibility Notes

The final benchmark execution (`configs/experiment_fix2.yaml`, `data/results_fix2/`, `docs/figures_fix2/`) incorporates both the Audit-1 code/evaluation fixes and Fix Plan 2's pre-fix location tags (`data/curated_bugs_tagged.json`, 635 tagged AST edit operations):

- **Pre-Fix AST Location Tagging (Fix Plan 2):** `src/ast_diff/gumtree_normalizer.py` appends `[pre-fix line N]`, `[pre-fix lines A-B]`, or `[pre-fix: inserted before line N]` to every AST action (while `src/ast_diff/hyrep.py` strips tags before hunk matching), giving the Treatment arm the same pre-fix line pointers as raw unified diff `@@` headers.
- **Deterministic Baseline & Line-Span Matching (`pipeline.py`, `configs/experiment_fix2.yaml`):** Restricting faulty-method matching to the manifest line span removes overload widening, and the fixed 50-test seed-42 passing+failing baseline (`fdg_use_full_relevant_suite: false`, `fdg_suite_timeout_sec: 1000000`) eliminates machine-speed timeout drift (`0`–`50` passing tests, median `34`, mean `32.84`, total `1,806` across `55` spectra; offline trigger-only baseline mAP `0.2168 -> 0.2913 / 0.2899`).
- **Automated Strict Oracle & Isolation Fixes:** `oracle.py` classifies caught-exception `fail()` tests directly as `VALID_EXCEPTION` (`4` `raw_diff`, `2` `ast_edit`), `sandbox.py` cleans `.classes_instrumented` after coverage, `run_experiment.py` deletes `postfix_root` pre-trial and assigns PID/UUID per-trial work directories (`0` folder collisions across all `150` trials), and `scripts/verify_isolation.py` verified `75/75` clean checkouts (`data/results_fix2/isolation_audit.json`).
- **71-Bug Single-Method Sensitivity Check:** Excluding `Lang-13`, `Lang-64`, `Math-15`, and `Math-61` leaves `71` clean single-method bugs with unchanged conclusions: strict validity **37/71 (52.1%) vs. 32/71 (45.1%)** ($p = 0.3018$), LIBRO validity **46/71 (64.8%) vs. 38/71 (53.5%)** ($p = 0.1153$), and paired Ochiai FDG **0.5166 vs. 0.5162** ($N = 27$, $p = 0.8658$).
- **Raw-Diff Header Fix Note:** `extract_raw_git_diff` in `src/ast_diff/gumtree_normalizer.py` is patched to emit clean `a/`/`b/` headers for future curation, while `data/curated_bugs_tagged.json` kept the `raw_diff` strings from `data/curated_bugs_clean.json` (`aa/`/`bb/`) to isolate the effect of adding pre-fix location tags to `ast_edit_script`.

---

## Key Design Decisions & Advisor Guidance Alignment

| Decision | Source / Resolution |
|:---------|:--------------------|
| **Task Framing** | Post-fix Bug-Reproducing Test (BRT) generation (reframed per Prof. Shin Yoo's Aug 7–8 guidance) |
| **Enclosing-Method Context & Line Tags** | `inline_enclosing_method: true` in `configs/experiment_fix2.yaml` (Prof. Yoo's Nov 25 guidance) + pre-fix line location tags in `data/curated_bugs_tagged.json` (Fix Plan 2) |
| **Dual Exclusion Audits** | Explicit exclusion criteria and logs for both Defects4J (`data/exclusion_log_clean.json`) and Multi-SWE-bench (`data/swe_bench_exclusion_log.json`, Prof. Yoo's Nov 25 guidance) |
| **Primary Validity Criterion** | Strict assertion failure on pre-fix and pass on post-fix (Proposal Sec. 4.5); LIBRO fail/pass reported secondarily (caught-exception `fail()` classified as `VALID_EXCEPTION`) |
| **Diagnostic Metric & Baseline** | An & Yoo (ISSTA 2022) FDG ("Start with FDG", Nov 25 guidance), reporting both the trigger-only baseline and a deterministic 50-test seed-42 passing+failing baseline (`configs/experiment_fix2.yaml`) |
| **Triggering-Test Isolation** | `scripts/run_experiment.py` calls `PrefixSandbox` (`src/mcp/sandbox.py`) directly with physical `tests.trigger` redaction, unique PID/UUID work dirs, and pre-trial removal of `postfix_root` (`data/results_fix2/isolation_audit.json`: 75/75 passed) |
| **Contamination Scope** | Anticipated risk in Proposal Sec. 5.1; Multi-SWE-bench (Java) curation audited with written exclusion rules; end-to-end execution deferred to future work |
| **Future Work: HyRep-BRT** | Conceptual hybrid representation (`src/ast_diff/hyrep.py`); un-evaluated in LLM trials and reserved for future work |
| **Repository Name** | Historical identifier `ast-regression-test-gen` preserved for git remote/workspace stability |

---

## References

- Gabin An and Shin Yoo. *FDG: A Precise Measurement of Fault Diagnosability Gain of Test Cases.* ISSTA 2022.
- René Just et al. *Defects4J: A Database of Existing Faults.* ISSTA 2014.
- Jean-Rémy Falleri et al. *Fine-Grained and Accurate Source Code Differencing.* ASE 2014.
- W. Eric Wong et al. *The DStar Method for Effective Software Fault Localization.* IEEE TR 2014.
