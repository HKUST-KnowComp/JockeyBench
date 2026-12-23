# Running a model

Both workflows talk to an OpenAI-compatible chat-completions endpoint that supports tool calling with the settings you send.
**OpenAI's own reasoning models do not qualify:** when we probed them in November 2026, the Chat Completions API rejected function
tools combined with reasoning. They need a proxy that translates to the Responses API. The commands below use the real archive
([DATA.md](DATA.md)); add `--config demo/<workflow>.json` to run them on the fabricated races of `jockeybench demo` instead.
An endpoint receives pseudonymised records of your licensed data, so use only services your JRDB agreement allows.

## Provider file

Copy [`configs/provider.example.json`](../configs/provider.example.json), which has the settings of the paper's DeepInfra runs.
Files named `provider*.json` are ignored by git.

| Field | Meaning |
| --- | --- |
| `base_url`, `model` | Endpoint and requested model |
| `api_key_env` | Name of the environment variable that holds the key; the key itself is never read from a file |
| `response_model` | The name the endpoint reports, when it differs from `model` (for example a dated snapshot) |
| `temperature`, `seed`, `reasoning_effort` | Sent as given; omit a field to use the provider's default |
| `output_token_field` | `max_tokens`, or `max_completion_tokens` (code-as-policy only) |
| `timeout_seconds`, `retry_*` | Request timeout and bounded backoff. Failed attempts are recorded and use up no model call |
| `input_usd_per_million`, `output_usd_per_million`, `reservation_output_tokens` | Prices, and the output size reserved per request |
| `max_estimated_cost_usd` | Stops the run before spent plus reserved cost reaches this amount |

**The run stops if the endpoint answers as another model.** Some hosts serve a replacement for a retired model without an error.

A cost limit counts the reservation of failed requests too, so set it well above the expected spend on a busy endpoint. In
LLM-as-policy it applies to each session (warmup, one race, one update), not to the whole run. In the paper, one Reflect run on
DeepInfra cost between $0.03 and $7.

## Code-as-policy

```bash
jockeybench code-as-policy doctor                          # check the source and the schedule
jockeybench code-as-policy --arm A run --run-id m --provider-config provider.local.json
jockeybench code-as-policy --arm S run --run-id m-frozen --provider-config provider.local.json --initial-from m
jockeybench code-as-policy report --run-id m
jockeybench code-as-policy --arm A replay-audit --run-id m     # re-serve every response, recompute every fee and score
jockeybench code-as-policy --arm A reexecute-audit --run-id m  # re-run every sealed program
```

* `--arm A` is Reflect and `--arm S` is Frozen. Frozen makes no model call.
* `--config configs/smoke.json` runs six races on two days as a first check.
* A run that exits with code 3 has an interrupted request: repeat the same command to resume it.
* One runs root (`JRDB_RUNS`) holds one active run. Use separate roots to run models in parallel.
* `jockeybench code-as-policy compare A.json.gz B.json.gz` pairs two `report.json.gz` files race by race.

## LLM-as-policy

```bash
jockeybench llm-as-policy run --run-id m-llm --provider-config provider.local.json --arm adaptive
jockeybench llm-as-policy run --run-id m-llm-frozen --provider-config provider.local.json --arm frozen --initial-from m-llm
jockeybench llm-as-policy report --run-id m-llm
jockeybench llm-as-policy replay-audit --run-id m-llm
```

* `--arm adaptive` is Reflect and `--arm frozen` is Frozen. Prices, `reservation_output_tokens` and `max_estimated_cost_usd` are required.
* `--config configs/llm-as-policy-smoke.json` runs six races on two days.
* A stopped run cannot be resumed; start again under a new name.
* A failed plan update keeps the previous plan, except on the first day, where it stops the run. Failed days are in `updater_failed_days`.
* `score.common_net` is the net score of the paper's workflow comparison (Appendix A.5.2), as a total: divide it by the number of races.

## Settlement

```bash
jockeybench analyze settle --run-id m m-r2 m-r3   # flat WIN and capped Kelly, per run and for the mean of the runs
```

This works for runs of both workflows and is purely retrospective: agents never see odds, and no bet is placed.

When the top pick was scratched, flat WIN backs the next starter, as in Table 2. Add `--refund-scratched` to refund the ticket
instead, as in the workflow comparison (Table 13). Capped Kelly always refunds.
