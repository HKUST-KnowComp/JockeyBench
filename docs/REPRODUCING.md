<a name="reproducing-the-program-setting"></a>

# Reproducing the code-as-policy workflow

This document covers the code-as-policy workflow on macOS, Linux and [Windows through WSL2](WINDOWS.md).
LLM-as-policy has its own [guide](RESEARCH.md).

## Reported results

The [results](../results/README.md) follow arXiv v2: 29 configurations, each with five Reflect runs (arm A)
paired with five Frozen controls (arm S), 145 pairs in total. All use the same 324 races across 10 race days,
from 2024-01-06 to 2024-02-03. Failed or default predictions within a run remain in its scores.
`configs/paper.json` is the per-run protocol; it does not itself launch five repetitions.

## Configuration

`configs/paper.json` is the main-cohort protocol, and it equals the defaults of `jockeybench.config.Config`:

| Setting | Value |
| --- | --- |
| Window | ten race days from 2024-01-01 (`smoke_days: 10`, `schedule_mode: full`: every eligible race of each day) |
| Protocol / projection | `economic-v1` / `objective-v5` |
| Tariff | `score-yen-v2`, multiplier 0.5, hit bonus 100, smoothing 0.02 |
| Allowances | 40 model calls in warmup and 20 per reflection (5 reserved for repair); 1,000 tool calls per phase; 400,000 / 100,000 evidence cells |
| Machine ceilings | 1,800 s per job, 120 CPU-s per prediction job, 10 GiB RSS, 5 GiB storage per runs root, 4 numerical threads |

Reference programs: `--reference R0|R1|R2|R3` (default 87 support races for the fit). The paper's
R2 reference reached a smoothed log gain of 0.343 on its 324-race window.

## Protocol version

The paper's runs used protocol 0.6.0. This repository ships protocol 0.6.1, which corrects agent-visible
sentences that contradicted the rules the runtime enforces. For example, probabilities were called optional
although a prediction without them was always rejected. Execution and scoring rules are unchanged. Every
corrected sentence is listed, old and new, in [protocol/revisions.py](../src/jockeybench/protocol/revisions.py),
and `tests/test_specification.py` checks that reverting them gives the 0.6.0 text exactly.

On the paper window the simple logit baseline (R2) run by this code matches the original runtime race by race:
the same schedule, sealed predictions, scores and non-CPU ledger entries, with a mean smoothed log gain of 0.343.
The two differ only in measured CPU fees (4,932.81 vs 4,932.72 score-yen in total).

## What does not reproduce exactly

* **Model behaviour.** Provider outputs are not deterministic even at temperature 0, and served models
  change. Compare distributions over independent repetitions, not single trajectories.
* **Your data.** A new purchase may differ in coverage or revisions from the paper's archive, so the
  schedule and race count can differ. The pseudonymisation key is private: identifiers differ, and
  programs that hash them (R3 does, for pedigree tokens) compute slightly different features.
* **Your environment.** Every trajectory records, and shows agents, the Python version, the OS and its
  release, the thread count, the hash seed, and whether numpy, scipy, sklearn, pandas and statsmodels
  can be imported. It does not record library versions, so resume and the audits do not detect a
  changed numpy or scipy. Use the pinned lock file: other library versions can change floating-point
  results.
* **Wall-clock-dependent paths.** Job timeouts and the `seconds` counters depend on the machine.
  Prices use measured CPU time, not wall time.
