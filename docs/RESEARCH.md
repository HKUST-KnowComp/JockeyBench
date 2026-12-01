<a name="active-research"></a>

# LLM-as-policy

`jockeybench llm-as-policy` (`jockeybench research` as an alias) runs the LLM-as-policy workflow on the
shared JockeyBench engine on macOS, Linux, and [Windows through WSL2 with Ubuntu 22.04](WINDOWS.md).

## Lifecycle and profile

`jockeybench-research-v1` is the LLM-as-policy profile:

1. **Reflect** (`--arm adaptive`) builds an initial evidence plan (`acquisition policy` in the code) from
   historical support before the configured origin, subject to the warmup's publication-time boundary.
2. Before each race, the plan selects evidence; a fresh LLM call produces the sealed forecast.
3. Outcomes are released at the day boundary, and the framework builds a daily feedback Frame.
4. Reflect may revise its plan for later days. **Frozen** (`--arm frozen`) loads the exact initial plan from a
   completed matching Reflect run and neither warms up again nor runs the updater.

The updater after the first race day must pass its lifecycle check before the second day starts.
From the second day onward, a failed check retains the previous validated plan and execution
continues. Each check is saved in `updater-checkpoint-<day>.json`; the final report lists the failed
dates in `updater_failed_days`, including a failure after the last race day. A candidate saved during
an unsuccessful updater session remains in the audit records, while the previous plan stays active.

The warmup is identified as `jockeybench-research-warmup-v1`. It uses the shared engine's source
projection and services, and its output is the initial evidence plan of the evaluated trajectory.

The workflow uses `Config` with core `arm: "A"` and `tariff.hit_bonus_yen: 0`.
Select the LLM-as-policy arm with `--arm adaptive` or `--arm frozen` (`--arm A|S` is for code-as-policy).
Score-yen charges remain distinct from provider USD and from real betting profit; see `research/common_scoring.py`.

## Provider settings

Write a `provider.local.json` file for an OpenAI-compatible chat-completions endpoint that supports tool calling.
Keys are read only from the named environment variable.

```json
{
  "base_url": "https://api.example.com/v1",
  "model": "example-model",
  "api_key_env": "JOCKEYBENCH_API_KEY",
  "temperature": 0,
  "output_token_field": "max_tokens",
  "timeout_seconds": 900,
  "retry_attempts": 1,
  "input_usd_per_million": 0.5,
  "output_usd_per_million": 1.5,
  "reservation_output_tokens": 65536,
  "max_estimated_cost_usd": 1
}
```

LLM-as-policy requires positive finite prices, timeout and cost ceiling, positive integer retry
and reservation limits, and `output_token_field: "max_tokens"` (`research_profile` defaults to
`"jockeybench-research-v1"` when omitted, so the same file also works with `code-as-policy`).
Optional `seed`, `reasoning_effort`, `retry_base_seconds` and `retry_max_seconds` follow the provider
transport. Unknown fields, embedded credentials and other output-token fields are rejected.

`max_estimated_cost_usd` applies separately to the warmup, each race's prediction session and each
daily updater session. **It is not a total-trajectory spending cap**, so a trajectory can spend more
than this value across its sessions. Reports list provider USD separately from the score-yen ledger.

Only call providers permitted by your data agreement.

## Commands

From a checkout that contains `.experiment-host` (see [data](DATA.md)):

```bash
touch .experiment-host
export JRDB_SOURCE="$PWD/data/private/expanded.sqlite" JRDB_RUNS="$PWD/runs"
export JOCKEYBENCH_API_KEY=...

.venv/bin/jockeybench llm-as-policy --config configs/research.json doctor
.venv/bin/jockeybench llm-as-policy --config configs/research.json run \
  --run-id research-adaptive --provider-config provider.local.json --arm adaptive
.venv/bin/jockeybench llm-as-policy --config configs/research.json report --run-id research-adaptive
.venv/bin/jockeybench llm-as-policy --config configs/research.json replay-audit --run-id research-adaptive

.venv/bin/jockeybench llm-as-policy --config configs/research.json run \
  --run-id research-frozen --provider-config provider.local.json --arm frozen \
  --initial-from research-adaptive
```

`configs/research.json` runs the 324-race paper window (10 race days); use `configs/research-smoke.json` for a
quick two-day, six-race check.

Frozen's `--initial-from` run must be a completed Adaptive run under the same managed root, with matching config,
provider, source, code, platform environment and schedule. Initial-plan and warmup-accounting
identities are checked. Every new run requires a new name; stopped or interrupted LLM-as-policy runs are
not resumed.

The report gives two net scores as trajectory totals. Both use the same log reward and deduct the same weighted
research fees, including the warmup cost once:

* **`score.common_net`** adds the centered Top-1 term, `100 × (hit − 1/n)`, for every scorable forecast. This is
  the net score of the paper's workflow comparison (Appendix A.5.2); divide by 324 for the per-race value.
* **`score.aligned_net`** adds that term only for forecasts the predictor delivered directly or after repair.
  This is the objective stated in the forecast prompt.

For an exact replay audit or a matched Frozen control, keep the source revision recorded in the run's manifest.

## Source history

The LLM-as-policy modules were imported from an earlier standalone package; original and migrated file hashes
are recorded under [provenance](../provenance/active-research/README.md).
