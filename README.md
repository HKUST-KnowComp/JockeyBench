# JockeyBench: The Racing Analyst's Last Exam

English | [简体中文](README.zh-CN.md) · [Paper](https://arxiv.org/abs/2610.19589v2) · [Project page](https://hkust-knowcomp.github.io/JockeyBench/)

JockeyBench is a leakage-controlled replay benchmark for LLM forecasting agents, built on 12 years of Japanese horse racing.
An agent forecasts 324 races over 10 race days. It buys evidence through priced tools, never sees odds or expert ratings, and
learns the results only after each day's forecasts are sealed.

| Workflow | What decides each race | Command |
| --- | --- | --- |
| **Code-as-policy** | A Python predictor the agent writes and may revise after each race day | `jockeybench code-as-policy` |
| **LLM-as-policy** | A fresh LLM call, fed by an evidence plan the agent writes and may revise | `jockeybench llm-as-policy` |

Each **Reflect** run, which revises daily, has a **Frozen** twin that keeps the same initial predictor or plan.

## Quick start

Python 3.13 on macOS or Linux; Windows runs through [WSL2](docs/WINDOWS.md).
On Ubuntu, first run `sudo apt-get install bubblewrap libseccomp2 libarchive-tools lsof build-essential`.

```bash
git clone https://github.com/HKUST-KnowComp/JockeyBench.git && cd JockeyBench
python3.13 -m venv .venv && source .venv/bin/activate
pip install -r requirements-lock.txt && pip install --no-build-isolation --no-deps -e .
jockeybench demo
```

`demo` runs the full pipeline on fabricated races in under a minute: evidence purchase, a sandboxed program, sealed forecasts,
scoring, betting settlement and both audits. It needs no data, no API key and no model.

To try your own model on the same fabricated races, describe an OpenAI-compatible endpoint with tool calling ([limits](docs/RUNNING.md)):

```bash
cp configs/provider.example.json provider.local.json   # edit the endpoint, model and prices
export JOCKEYBENCH_API_KEY=...
jockeybench code-as-policy --config demo/code-as-policy.json run --run-id my-model --provider-config provider.local.json
```

## Evaluate a model on the real races

JRDB data are licensed and are not distributed here. With your own subscription:

1. Build the database from your archives: [docs/DATA.md](docs/DATA.md).
2. Run the Reflect arm, then its Frozen twin: [docs/RUNNING.md](docs/RUNNING.md).

```bash
touch .experiment-host   # marks the checkout that may read real data
export JRDB_SOURCE="$PWD/data/private/expanded.sqlite" JRDB_RUNS="$PWD/runs"
jockeybench code-as-policy --arm A run --run-id my-model --provider-config provider.local.json
jockeybench code-as-policy --arm S run --run-id my-model-frozen --provider-config provider.local.json --initial-from my-model
```

The defaults are the paper's protocol. The paper reports five such pairs per configuration.

## Results

Top of Table 2 (code-as-policy, mean of five runs). All 29 configurations and the workflow comparison are in [results](results/README.md).

| Model | Net / race | Log gain | Top-1 % | Kelly % | Flat WIN % |
| --- | ---: | ---: | ---: | ---: | ---: |
| GPT-6-Astra | +61.3 | 0.523 | 30.0 | −3.2 | −7.8 |
| GPT-6.1-Sol | +59.5 | 0.525 | 28.5 | −12.4 | −10.9 |
| Gemini 4 Argon | +54.2 | 0.471 | 27.4 | −22.8 | −16.9 |
| Claude Opus 5.5 | +53.1 | 0.453 | 27.5 | −21.2 | −13.1 |
| GPT-6.1-Terra | +52.6 | 0.460 | 26.9 | −22.6 | −16.5 |
| *Large-sample logit baseline* | – | 0.462 | 25.3 | −32.8 | −25.0 |
| *Closing market* | – | 0.757 | 34.0 | – | −19.4 |

No configuration is profitable at official dividends, which include the 20% takeout.

## What you can reproduce

| Paper | Here | Needs |
| --- | --- | --- |
| Tables 2, 3, 8, 13 and 14, with standard errors and Holm tests | `python scripts/check_results.py`, from the per-run files in [results](results/README.md) | nothing |
| Simple logit and uniform references | `jockeybench code-as-policy run --run-id R2 --reference R2` (or `R0`) | JRDB |
| Offline baselines and market references (Table 6) | `jockeybench analyze baselines --features F18 FAGENT FV5` | JRDB |
| Kelly and flat WIN settlement | `jockeybench analyze settle --run-id my-model` | JRDB |
| A new model, either workflow | the commands above | JRDB, an endpoint |
| The GPT, Claude and Gemini rows | not runnable: their client adapters are not released | – |

[docs/REPRODUCING.md](docs/REPRODUCING.md) lists the client behind each configuration, retired models and what can differ.

## Repository

| Path | Contents |
| --- | --- |
| [`src/jockeybench/`](src/jockeybench) | The benchmark; [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) maps the modules and states the protocol |
| [`configs/`](configs) | The paper protocol, smoke-test variants and an example provider file |
| [`prompts/`](prompts) | The prompts and tool schemas the paper's agents read (Appendix C) |
| [`results/`](results) | Per-run aggregates and the paper's tables |

## Citation

```bibtex
@article{xie2026jockeybench,
  title   = {JockeyBench: The Racing Analyst's Last Exam},
  author  = {Xie, Zhongwei and Li, Xingsu and Yu, Jingqiao and Wang, Zihao and Hong, ChiTat and Wang, Zhaowei and
             Du, Weizhi and Liu, Yuxuan and Jing, Huihao and Bai, Jiaxin and Song, Yangqiu},
  journal = {arXiv preprint arXiv:2610.19589},
  year    = {2026}
}
```

## License

Code, prompts and tests are under the [MIT License](LICENSE). JRDB data and anything derived from them stay under each user's own
JRDB agreement; see the [notice](NOTICE.md).
