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
│   ├── pilot_65.yaml        # Initial 65-bug pilot config + passing-test FDG evaluation
│   └── experiment.yaml      # Full 80-bug rerun config (patched AST + inline method + 3 repeats)
├── data/                    # Dataset artifacts (curated_bugs*.json, exclusion_log*.json, multi_swe_java.json)
├── docs/
│   ├── figures/             # LaTeX tables (table_rq1.tex, table_rq2.tex, table_summary_metrics.tex) and 300-DPI plots
│   └── thesis/              # Complete graduation research thesis (thesis.tex, references.bib, thesis.pdf)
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

Evaluated on $N=75$ Defects4J single-method bugs across Apache Commons-Lang (38 bugs) and Commons-Math (37 bugs) with `gpt-5.2` (temperature 0.0, 150 total trials, `configs/experiment.yaml`) using non-lossy, literal-preserving GumTree AST edit scripts (header-noise filtered) and inlined pre-fix enclosing method context, curated cleanly from 139 scanned Defects4J bugs (63 multi-method exclusions, 0 GumTree parse failures, 0 execution aborts):

| Metric | Raw Diff (Control) | AST Edit Script (Treatment) | Comparison / Statistical Test |
|:-------|:-------------------|:----------------------------|:------------------------------|
| **Strict Assertion Validity (Primary, RQ1)** | 49.3% (37/75) | **53.3%** (40/75) | McNemar $p = 0.6072$ (n.s.) |
| **LIBRO Fail/Pass Validity (Secondary, RQ1)** | 64.0% (48/75) | **68.0%** (51/75) | McNemar $p = 0.6636$ (n.s.) |
| **Mean FDG (Ochiai, Strict Paired, $N=31$)** | **0.5157** | 0.5136 | Wilcoxon $p = 0.4990$ (7 of 31 pairs differ), $\hat{A}_{12} = 0.484$ (3 AST wins / 24 ties / 4 raw wins; sign $p = 1.0000$) |
| **Mean FDG (DStar $*=2$, Strict Paired, $N=31$)** | **0.5021** | 0.5000 | Wilcoxon $p = 0.3980$ (7 of 31 pairs differ), $\hat{A}_{12} = 0.484$ |
| **Realised Mean $\Delta\text{AP}$ (Ochiai, $N=31$)** | **+0.1347** | +0.1213 | Wilcoxon $p = 0.6547$ (2 of 31 pairs differ), $\hat{A}_{12} = 0.500$ |
| **Method acc@3 (Strict Paired, $N=31$)** | 25 ($\Delta = +2$) | **26** ($\Delta = +3$) | Baseline = 23 |
| **Expected Diagnosability $E[\text{FDG}]$ (Strict, $N=75$)** | 0.2540 | **0.2677** | Wilcoxon $p = 0.6849$ (22 of 75 pairs differ), $\hat{A}_{12} = 0.513$ |
| **Mean Token Overhead (RQ3)** | **18,057 tokens** | 21,976 tokens | **+21.7% overhead** with AST (2.09 vs. 2.21 attempts) |

**Key Findings:** In the 75-bug clean rerun, there is no significant difference between AST edit scripts and raw unified diffs on strict assertion validity (53.3% [40/75] vs. 49.3% [37/75]; McNemar $p = 0.6072$), and no significant difference between AST edit scripts and raw unified diffs on LIBRO fail/pass validity (68.0% [51/75] vs. 64.0% [48/75]; McNemar $p = 0.6636$). By project: on Lang, AST had higher numeric rate on strict (50.0% vs. 42.1%) and LIBRO (71.1% vs. 63.2%) (n.s.); on Math, both tied on strict (56.8%) and LIBRO (64.9%). Over jointly valid pairs, there is no significant difference between AST edit scripts and raw unified diffs on paired Ochiai FDG (0.5136 vs. 0.5157; $N_{\text{paired}}=31$, 7 of 31 pairs differ [3 AST wins / 24 ties / 4 raw wins], Wilcoxon $p = 0.4990$) (nearly all exact ties execute identical lines); there is no significant difference between AST edit scripts and raw unified diffs on global $E[\text{FDG}]$ (0.2677 vs. 0.2540; $N=75$, 22 of 75 pairs differ, Wilcoxon $p = 0.6849$). Diagnostic FDG/SBFL spectra incorporate both `tests.trigger` failing tests and all verified passing tests discovered across `tests.relevant` (within the per-bug suite timeout). For RQ3 efficiency, AST edit scripts incurred +21.7% mean token overhead (21,976 vs. 18,057 tokens; 2.21 vs. 2.09 attempts). The 150 original trials do not record the request settings. The code sends `temperature=0` and `reasoning_effort="none"` (`src/agent/llm_client.py:185-187`). The trial files cannot show whether the API accepted both settings.
<!-- END_AUTOGEN_RESULTS -->

### Audit-1 Sensitivity & Reproducibility Notes

Following an independent code-and-data audit (Nov 29, 2026), the codebase and analysis incorporate the following corrections and sensitivity checks (numbers below combine offline recomputations on `data/results_rerun/` with the audit's verified Docker/API runs):

- **Strict Assertion Reclassification (`oracle.py` D4):** Ten tests previously counted as `VALID_ASSERTION` caught a project exception and called `fail()` inside the `catch` block (6 `raw_diff`: `Lang-19, 45, 51, 57, Math-8, 58`; 4 `ast_edit`: `Lang-37, 45, 57, Math-61`). Reclassifying them to `VALID_EXCEPTION` yields **37/75 (49.3%) vs. 40/75 (53.3%)** strict validity (McNemar $p = 0.6072$, $N_{\text{paired}} = 31$; pre-reclassification counts were 43/75 vs. 44/75, $p = 1.0000$; note `Lang-37` and `Math-61` check specific exception types).
- **Faulty-Method Matching (`pipeline.py` D2) & Baseline Sensitivity:** Restricting faulty-method matching to the manifest line span removes overload widening across 19 spectra and reverses the mAP ordering under the stored spectra (**0.6094 -> 0.7441 raw vs. 0.7307 AST** at $N=31$ post-D4; **0.6179 -> 0.7445 raw vs. 0.7318 AST** at $N=33$ pre-D4). Under the audit's fixed 50-test seed-42 baseline with no timeout (Docker Run B, $N=33$), acc@1 is **12 / 18 / 17** and mAP is **0.5872 / 0.6881 / 0.6755** (Ochiai FDG: 0.5141 raw vs. 0.5122 AST, $p = 0.310$). Under the proposal's trigger-tests-only baseline (An & Yoo 2022 protocol, $N=33$), acc@1 is **2 / 2 / 2**, acc@3 is **8 / 12 / 12**, mAP is **0.2554 / 0.3011 / 0.2993**, and Ochiai FDG is **0.5009 vs. 0.5003** (Pratt Wilcoxon $p = 0.280$).
- **RQ3 Clean Token Overhead (+29.6%):** Three original trials (`Lang-5 ast_edit`, `Lang-6 ast_edit`, `Lang-9 raw_diff`) suffered shared work-folder collisions (`"not a valid working directory"`). Re-running those 3 trials cleanly in the audit shifts RQ3 mean token overhead from **+21.7%** (on-disk trial files) to **+29.6%** (**21,765.7 vs. 16,801.0** tokens/trial; **2.16 vs. 2.04** attempts; `ast_edit` `FAIL_FAIL` $14 \to 13$, `PREFIX_PASS` $9 \to 10$), with zero change to RQ1 validity or RQ2 FDG.
- **71-Bug Single-Method Robustness Check:** Marking `Lang-13` and `Lang-64` as multi-method (`is_single_method_fix: false`) and excluding the 2 borderline bugs (`Math-15`, `Math-61`) leaves 71 strict single-method bugs with unchanged conclusions: strict validity **35/71 vs. 39/71** ($p = 0.4240$) post-D4 (41/71 vs. 42/71 pre-D4, $p = 1.0000$), LIBRO validity **45/71 vs. 49/71** ($p = 0.5034$), and paired Ochiai FDG **0.5160 vs. 0.5139** ($N = 30$, $p = 0.4990$).
- **Pending Paid-Rerun Fixes:** Fixes for `.classes_instrumented` cleanup (`sandbox.py`), `aa/` raw-diff headers (`gumtree_normalizer.py`), unique PID/UUID trial directories, and pre-trial `postfix_root` deletion (`run_experiment.py`) are implemented in code for any future rerun.

---

## Key Design Decisions & Advisor Guidance Alignment

| Decision | Source / Resolution |
|:---------|:--------------------|
| **Task Framing** | Post-fix Bug-Reproducing Test (BRT) generation (reframed per Prof. Shin Yoo's Aug 7–8 guidance) |
| **Enclosing-Method Context** | `inline_enclosing_method: true` in `configs/experiment.yaml` (Prof. Yoo's Nov 25 guidance; initial 65-bug pilot used on-demand `get_context` in `configs/pilot_65.yaml`) |
| **Dual Exclusion Audits** | Explicit exclusion criteria and logs for both Defects4J (`data/exclusion_log_clean.json`) and Multi-SWE-bench (`data/swe_bench_exclusion_log.json`, Prof. Yoo's Nov 25 guidance) |
| **Primary Validity Criterion** | Strict assertion failure on pre-fix and pass on post-fix (Proposal Sec. 4.5); LIBRO fail/pass reported secondarily (with caught-exception `fail()` calls reclassified as `VALID_EXCEPTION`) |
| **Diagnostic Metric & Baseline** | An & Yoo (ISSTA 2022) FDG ("Start with FDG", Nov 25 guidance), which starts from Defects4J failing tests (`tests.trigger`) only; our study reports both the trigger-only baseline and a passing+failing baseline (`tests.relevant` + `tests.trigger`, updated in `configs/experiment.yaml` to a deterministic 50-test seed-42 sample without timeout) |
| **Triggering-Test Isolation** | `scripts/run_experiment.py` calls `PrefixSandbox` (`src/mcp/sandbox.py`) directly (rather than starting `src/mcp/server.py`) with physical `tests.trigger` redaction and pre-trial removal of `postfix_root` (Proposal Sec. 4.3 + Aug 12 isolation check; 0 of 323 attempts used file/process APIs) |
| **Contamination Scope** | Anticipated risk in Proposal Sec. 5.1; Multi-SWE-bench (Java) curation audited with written exclusion rules; end-to-end execution deferred to future work |
| **Future Work: HyRep-BRT** | Conceptual hybrid representation (`src/ast_diff/hyrep.py`); un-evaluated in LLM trials and reserved for future work |
| **Repository Name** | Historical identifier `ast-regression-test-gen` preserved for git remote/workspace stability |

---

## References

- Gabin An and Shin Yoo. *FDG: A Precise Measurement of Fault Diagnosability Gain of Test Cases.* ISSTA 2022.
- René Just et al. *Defects4J: A Database of Existing Faults.* ISSTA 2014.
- Jean-Rémy Falleri et al. *Fine-Grained and Accurate Source Code Differencing.* ASE 2014.
- W. Eric Wong et al. *The DStar Method for Effective Software Fault Localization.* IEEE TR 2014.
