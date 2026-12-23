# Reproducing the paper

## Which client ran each configuration

All 29 configurations ran the same protocol and tools through one of four clients. This package contains the chat-completions client.

| Client in the paper | Configurations | Here |
| --- | --- | --- |
| Chat completions (DeepInfra) | GLM-5.3, GLM-5.3-Flash, MiMo-V2.6-Pro, MiMo-V2.6-Flash, Kimi-K3, Kimi-K3.1-Pro, DeepSeek-V4-Flash, DeepSeek-V4-Pro, DeepSeek-V4.1-Flash, Gemma-4-26B-A4B, Nemotron-3.5-Lightning, Nemotron-3-Ultra-550B, Qwen3.5-35B-A3B, Qwen3.5-9B | runnable |
| Chat completions, model since retired | Qwen3.8-2.4T-A95B, MiMo-V2.5-Pro, Hunyuan-4-Preview | DeepInfra now lists a replacement for these ids; the run stops instead of using it |
| Codex app-server | The eight GPT configurations | client not released |
| Claude Code | Claude Opus 5, Opus 5.5, Fable 5.1 | client not released |
| Gemini GenerateContent API | Gemini 4 Argon | client not released |

Availability was checked on 2026-12-22. The unreleased clients depend on local subscription logins or a vendor API. Another client can
be added by implementing `warmup`, `reflect` and `repair_strategy` as in [`agents/compatible.py`](../src/jockeybench/agents/compatible.py).

## Protocol and code versions

* **Code-as-policy.** The paper ran protocol 0.6.0. This package ships 0.6.1, which corrects sentences agents read that contradicted
  the enforced rules (for example, calling probabilities optional). Rules and scoring are unchanged. Every edit is listed in
  [`protocol/revisions.py`](../src/jockeybench/protocol/revisions.py), and [`prompts/`](../prompts) keeps the 0.6.0 text.
* **LLM-as-policy.** The paper's 27 runs used an earlier research code base. This package keeps its prompts, evidence-plan language,
  fees and scoring behind one portable command with a new warmup implementation. It has not been used to rerun the paper's models.
* **Not included:** the no-warmup, field-blinding and odds-visible controls (Appendix B), and PLACE settlement (Table 12), because the
  importer keeps WIN payouts only.

## Checked against the paper

On the paper's database, this version reproduces:

| Quantity | Paper | This version |
| --- | --- | --- |
| Simple logit (R2): log gain, net per race, Kelly, flat WIN | 0.343, +35.4, −46.8%, −24.6% | 0.3433, +35.4, −46.81%, −24.57%; both audits pass on 324 of 324 races |
| F18 / FAGENT / FV5, log gain (Table 6) | 0.462 / 0.523 / 0.608 | 0.4621 / 0.5227 / 0.6083 |
| Expert / pre-race / closing prices, log gain | 0.679 / 0.700 / 0.757 | 0.6789 / 0.6995 / 0.7567 |
| Kelly and flat WIN of all 145 Reflect runs (Table 2) | 29 rows | every run's Kelly profit to the yen, 13 runs in profit |
| The 54 workflow runs (Tables 3, 8, 13 and 14) | 108 run profits and all means | identical at the printed precision |

## Data span

The archive behind the paper covers 2015 to 2026. Every reported number uses races up to 3 February 2024: support and training races
end in 2023, and the window is 6 January to 3 February 2024. The importer accepts 2015 to 2025 and refuses 2026, which is a sealed holdout.

## What can differ

* **Models** are not deterministic, even at temperature 0, and hosts change what they serve. Compare several runs, not single ones.
* **Your archive** may differ from ours in coverage or revisions, which can change the schedule.
* **Pseudonyms** depend on your private key, so programs that hash identifier strings (reference R3 does) see other values.
* **The platform** changes floating-point details and CPU time, which is billed. Never resume a run on another machine type.

Use `requirements-lock.txt`: the runs record whether numpy, scipy and scikit-learn exist, but not their versions.
