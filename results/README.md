# Results

Results based on [arXiv:2610.19589v2](https://arxiv.org/abs/2610.19589v2), with the workflow update described below. All runs use the
same 324 JRA races over 10 race days (2024-01-06 to 2024-02-03).

| File | Contents |
| --- | --- |
| [`runs.csv`](runs.csv) | One row per code-as-policy run: 29 configurations × 5 rounds × Reflect and Frozen |
| [`runs-daily.csv`](runs-daily.csv) | Mean log gain of each of those runs on each race day |
| [`workflow-runs.csv`](workflow-runs.csv) | The 54 runs used to update Tables 3, 8, 13 and 14 |
| [`superseded-runs.csv`](superseded-runs.csv) | Original GLM-5.3 LLM-as-policy rounds 1 and 2 from arXiv v2 and the reason for replacement |
| [`paper-v2.json`](paper-v2.json) | Table values including the updated workflow comparison |

`python scripts/check_results.py` recomputes Tables 2, 3, 8, 13 (run profits) and 14 from these files, with every standard error and Holm-adjusted
p-value, and regenerates this page. `round` is the repeat number of the paper: rounds 1 to 3 of nine models form the workflow
comparison, and Appendix D cites repeats by it.

## Table 2: code-as-policy, 29 configurations

Each row averages 5 Reflect runs, each paired with a Frozen control. Rows are ranked by net score per race.

| Model | Net / race | Log gain ± SD | Top-1 % | Top-3 % | Reflect − Frozen ± SE | Predictors used | Kelly % | Flat WIN % |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| GPT-6-Astra | +61.3 | 0.523 ± 0.008 | 30.0 | 48.0 | 0.000 ± 0.000 | 1.0 | −3.2 | −7.8 |
| GPT-6.1-Sol | +59.5 | 0.525 ± 0.002 | 28.5 | 48.3 | 0.000 ± 0.000 | 1.0 | −12.4 | −10.9 |
| Gemini 4 Argon | +54.2 | 0.471 ± 0.017 | 27.4 | 45.9 | +0.001 ± 0.003 | 1.8 | −22.8 | −16.9 |
| Claude Opus 5.5 | +53.1 | 0.453 ± 0.030 | 27.5 | 46.0 | −0.001 ± 0.001 | 1.2 | −21.2 | −13.1 |
| GPT-6.1-Terra | +52.6 | 0.460 ± 0.028 | 26.9 | 46.3 | +0.006 ± 0.005 | 2.0 | −22.6 | −16.5 |
| Claude Opus 5 | +51.4 | 0.469 ± 0.039 | 27.5 | 45.7 | −0.001 ± 0.003 | 3.4 | −14.9 | −12.8 |
| Claude Fable 5.1 | +50.7 | 0.456 ± 0.048 | 26.7 | 45.6 | +0.007 ± 0.011 | 5.0 | −26.2 | −16.3 |
| GPT-5.6-Sol | +50.6 | 0.473 ± 0.023 | 27.8 | 45.9 | +0.004 ± 0.004 | 4.2 | −11.7 | −9.8 |
| GPT-6-Sol | +50.2 | 0.471 ± 0.019 | 27.3 | 45.4 | +0.009 ± 0.004 | 4.2 | −13.4 | −10.8 |
| GLM-5.3 | +38.6 | 0.401 ± 0.054 | 24.6 | 43.5 | +0.017 ± 0.010 | 5.8 | −23.1 | −16.2 |
| Qwen3.8-2.4T-A95B | +37.7 | 0.367 ± 0.048 | 24.6 | 43.1 | +0.030 ± 0.012 | 4.2 | −16.9 | −13.3 |
| MiMo-V2.6-Pro | +35.5 | 0.338 ± 0.195 | 24.6 | 42.9 | +0.203 ± 0.027\* | 4.8 | −7.2 | −6.9 |
| Kimi-K3 | +32.2 | 0.348 ± 0.112 | 24.8 | 42.7 | +0.354 ± 0.049\* | 5.4 | −12.0 | −11.8 |
| Hunyuan-4-Preview | +30.5 | 0.354 ± 0.202 | 23.2 | 40.7 | +0.018 ± 0.008 | 7.8 | −32.6 | −17.2 |
| DeepSeek-V4.1-Flash | +30.0 | 0.323 ± 0.130 | 23.8 | 41.3 | −0.068 ± 0.017 | 5.8 | −32.7 | −18.6 |
| Kimi-K3.1-Pro | +27.5 | 0.296 ± 0.201 | 24.9 | 43.4 | −0.056 ± 0.012\* | 6.8 | −28.4 | −16.5 |
| DeepSeek-V4-Flash | +23.7 | 0.242 ± 0.141 | 21.5 | 40.0 | +0.010 ± 0.027 | 4.0 | −34.8 | −22.7 |
| MiMo-V2.5-Pro | +23.2 | 0.179 ± 0.163 | 24.1 | 41.6 | +0.367 ± 0.035\* | 6.8 | −44.5 | −25.0 |
| GPT-6-Luna | +22.4 | 0.200 ± 0.162 | 18.6 | 36.9 | +0.035 ± 0.008\* | 3.0 | −54.1 | −29.7 |
| GLM-5.3-Flash | +22.0 | 0.286 ± 0.225 | 23.4 | 42.4 | +0.297 ± 0.047\* | 6.4 | −24.6 | −17.8 |
| DeepSeek-V4-Pro | +21.4 | 0.270 ± 0.162 | 21.0 | 39.1 | +0.166 ± 0.029\* | 5.8 | −16.4 | −15.1 |
| GPT-5.6-Luna | +20.6 | 0.214 ± 0.094 | 22.8 | 41.0 | −0.014 ± 0.009 | 4.6 | −38.6 | −20.6 |
| MiMo-V2.6-Flash | +20.5 | 0.202 ± 0.143 | 17.3 | 36.8 | +0.008 ± 0.008 | 3.4 | −48.3 | −28.8 |
| GPT-5.6-Terra | +14.7 | 0.170 ± 0.119 | 16.6 | 35.0 | −0.072 ± 0.016\* | 2.8 | −58.0 | −33.9 |
| Gemma-4-26B-A4B | +7.8 | 0.070 ± 0.063 | 17.0 | 34.4 | −0.009 ± 0.023 | 5.2 | −52.5 | −27.2 |
| Nemotron-3.5-Lightning | −0.6 | 0.000 ± 0.000 | 7.3 | 23.4 | 0.000 ± 0.000 | 1.4 | −56.6 | −25.0 |
| Nemotron-3-Ultra-550B | −10.2 | −0.083 ± 0.247 | 14.9 | 31.7 | +0.359 ± 0.061\* | 9.2 | −42.7 | −23.4 |
| Qwen3.5-35B-A3B | −25.2 | −0.218 ± 0.428 | 12.4 | 28.0 | −0.234 ± 0.133 | 10.6 | −67.5 | −40.7 |
| Qwen3.5-9B | −33.0 | −0.280 ± 0.291 | 13.2 | 28.6 | −0.304 ± 0.065\* | 13.0 | −60.9 | −20.4 |

\* significant after Holm correction over the 29 configurations.

| Reference | Net / race | Log gain | Top-1 % | Top-3 % | Kelly % | Flat WIN % |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Large-sample logit baseline | – | 0.462 | 25.3 | 45.9 | −32.8 | −25.0 |
| Simple logit baseline | +35.4 | 0.343 | 23.8 | 42.0 | −46.8 | −24.6 |
| Uniform | 0.0 | 0.000 | 7.1 | 23.4 | −57.8 | −26.0 |
| Closing market | – | 0.757 | 34.0 | 51.4 | – | −19.4 |

## Tables 3 and 8: code-as-policy vs. LLM-as-policy

9 models, 3 runs per model per workflow. Of the 27 LLM-as-policy runs, 5 resumed from a checkpoint
and 3 had their reports rebuilt after the last race. Neither procedure changed any sealed forecast.

After arXiv v2, we replaced GLM-5.3 LLM-as-policy rounds 1 and 2 with complete reruns because API rate limits
(HTTP 429) triggered the cost guard. This affected 27 of 29 fallback forecasts in round 1 and all 39 in round 2.
Of the 27 in round 1, 23 were tagged `cost_safety_stop` and 4 were tagged `runtime_failure` with the same cost stop
recorded at finalization. The two remaining fallbacks followed invalid terminal actions.

The updated GLM-5.3 and overall LLM-as-policy results therefore differ from v2. We kept round 3 and all code-as-policy
runs unchanged. The round 2 rerun includes seven scored day-1 fallbacks caused by model-generated requests exceeding
the context limit. See [`superseded-runs.csv`](superseded-runs.csv) for the original two runs.

| Workflow | Log gain | Top-1 % | Fee / race | Net / race | Kelly P&L (JPY) |
| --- | ---: | ---: | ---: | ---: | ---: |
| code-as-policy | 0.392 | 25.5 | 15.9 | 41.2 | −17,737 |
| LLM-as-policy | 0.317 | 22.0 | 24.9 | 21.4 | −39,274 |
| Code-as-policy better on | 7/9 | 8/9 | 9/9 | 8/9 | 7/9 |

| Model | Log gain: code | Log gain: LLM | Top-1 %: code | Top-1 %: LLM | Top-3 %: code | Top-3 %: LLM |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| DeepSeek-V4-Flash | 0.269 ± 0.180 | 0.297 ± 0.030 | 22.94 ± 2.28 | 22.22 ± 1.63 | 41.60 ± 3.08 | 41.70 ± 0.97 |
| DeepSeek-V4.1-Flash | 0.233 ± 0.052 | 0.277 ± 0.015 | 21.09 ± 4.03 | 21.50 ± 2.62 | 37.93 ± 1.70 | 41.87 ± 0.45 |
| GLM-5.3 | 0.422 ± 0.065 | 0.264 ± 0.032 | 25.82 ± 0.99 | 22.02 ± 2.97 | 44.03 ± 1.28 | 40.71 ± 0.53 |
| GLM-5.3-Flash | 0.410 ± 0.015 | 0.258 ± 0.012 | 25.00 ± 0.82 | 21.09 ± 1.78 | 44.14 ± 0.00 | 40.57 ± 0.86 |
| GPT-6-Astra | 0.520 ± 0.009 | 0.491 ± 0.028 | 30.14 ± 0.47 | 26.65 ± 1.55 | 48.15 ± 1.16 | 46.16 ± 0.49 |
| GPT-6-Luna | 0.236 ± 0.165 | 0.112 ± 0.146 | 20.58 ± 4.50 | 12.96 ± 5.56 | 40.12 ± 3.12 | 32.03 ± 7.08 |
| GPT-6-Sol | 0.474 ± 0.007 | 0.367 ± 0.027 | 28.19 ± 1.17 | 21.71 ± 1.70 | 45.68 ± 1.29 | 43.21 ± 0.36 |
| GPT-6.1-Sol | 0.524 ± 0.003 | 0.502 ± 0.008 | 28.40 ± 1.11 | 27.06 ± 0.64 | 47.87 ± 0.24 | 45.30 ± 0.59 |
| MiMo-V2.6-Pro | 0.438 ± 0.058 | 0.281 ± 0.040 | 26.95 ± 0.64 | 23.05 ± 2.87 | 45.64 ± 1.21 | 41.53 ± 1.93 |

## Columns

* **Net / race:** forecast reward minus research fees, in score-yen per race (paper §3.4). Tables 3 and 8 use the
  common workflow rescoring of Appendix A.5.2.
* **Log gain:** mean of ln[n · (0.98 p + 0.02 / n)] for the winner, with p the sealed win probability and n the
  field size. A uniform forecast scores 0.
* **± SD:** sample standard deviation across runs of the same configuration.
* **Top-1 / Top-3:** share of races whose top pick won / share of the predicted top three that finished in the top three.
* **Reflect − Frozen:** paired log-gain difference between daily revision and the frozen initial predictor, with a
  day-clustered standard error.
* **Predictors used:** mean number of distinct predictors a Reflect run deployed.
* **Kelly %:** return on a JPY 100,000 bankroll under WIN staking capped at 1% of the day-start bankroll.
* **Flat WIN %:** return of JPY 100 on the top pick of every race. Both are settled at official dividends, takeout included.

Two columns of the run files need care:

* **Flat WIN profit** treats a scratched top pick in two ways. `flat_win_profit_jpy` in `runs.csv` backs the next starter
  (Table 2, Appendix A.5.3). `flat_win_refund_profit_jpy` in `workflow-runs.csv` refunds the ticket (Table 13, Appendix A.5.5).
  For the runs in both files they differ by at most JPY 160.
* **Reward** in `workflow-runs.csv` pays the Top-1 term for every forecast (Appendix A.5.2), so `gross_reward` minus
  `research_fee` can differ from `net_per_race` in `runs.csv`, which pays it only for a validated predictor (§3.4).

All values are aggregates. No race, runner or JRDB record is included.
