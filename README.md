# JockeyBench: The Racing Analyst's Last Exam

English | [简体中文](README.zh-CN.md)

Code for **JockeyBench: The Racing Analyst's Last Exam**
([arXiv:2610.19589v2](https://arxiv.org/abs/2610.19589v2) · [project page](https://hkust-knowcomp.github.io/JockeyBench/)).

JockeyBench is a leakage-controlled replay benchmark built on 12 years of Japanese horse racing.
An agent forecasts 324 races over 10 race days. Market odds and expert ratings are withheld, evidence is
bought through priced tools, and outcomes are released only after each day's predictions are sealed.

| Workflow | What decides each race | Command |
| --- | --- | --- |
| **Code-as-policy** | A Python predictor the agent writes and may revise after each race day | `jockeybench code-as-policy` |
| **LLM-as-policy** | A fresh LLM call, fed by an evidence plan the agent writes and may revise | `jockeybench llm-as-policy` |

Every **Reflect** run, which revises daily, is paired with a **Frozen** control that keeps the agent's own
initial predictor or plan on the same races.

## Results

Top of Table 2 (code-as-policy, mean of five runs). The full 29 rows and the workflow comparison are in
[results](results/README.md).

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

The JRDB archive is licensed and is not distributed, so reproduction has three levels.

| Level | You need | You get |
| --- | --- | --- |
| 1. Check the reported numbers | Nothing | The aggregates behind Tables 2, 3 and 8: [`results/paper-v2.json`](results/paper-v2.json) |
| 2. Run the framework | Python 3.13 | The full pipeline on fabricated data: `pytest` |
| 3. Evaluate a model | Your own JRDB subscription and a model endpoint | A new row on the same 324 races |

Model outputs are not deterministic and a new JRDB download may differ from ours, so level 3 gives
comparable distributions, not identical trajectories. [Reproducing](docs/REPRODUCING.md) lists what can differ.

## Install

Python 3.13 on macOS or Linux. Windows runs through [WSL2](docs/WINDOWS.md).
On Ubuntu, first run `sudo apt-get install bubblewrap libseccomp2 libarchive-tools lsof build-essential`.

```bash
python3.13 -m venv .venv
.venv/bin/pip install -r requirements-lock.txt
.venv/bin/pip install --no-build-isolation --no-deps -e .
.venv/bin/pytest
```

The tests use fabricated data and call no model.

## Evaluate a model

1. **Build the database.** Download the JRDB archives with your own account and import them, as described
   in [data](docs/DATA.md).
2. **Describe the endpoint.** Write a `provider.local.json` for any OpenAI-compatible endpoint with tool calling,
   as described in [models](docs/MODELS.md).
3. **Run both arms.** Commands that read real data run only from a checkout that contains a `.experiment-host`
   file, a local guard against touching real data by accident.

```bash
touch .experiment-host
export JRDB_SOURCE="$PWD/data/private/expanded.sqlite" JRDB_RUNS="$PWD/runs"

# Code-as-policy: Reflect, then Frozen from the same initial predictor
.venv/bin/jockeybench code-as-policy --config configs/paper.json --arm A run \
  --run-id my-model --provider-config provider.local.json
.venv/bin/jockeybench code-as-policy --config configs/paper.json --arm S run \
  --run-id my-model-frozen --provider-config provider.local.json --initial-from my-model

# LLM-as-policy: Reflect, then Frozen from the same initial plan
.venv/bin/jockeybench llm-as-policy --config configs/research.json run \
  --run-id my-model-llm --provider-config provider.local.json --arm adaptive
.venv/bin/jockeybench llm-as-policy --config configs/research.json run \
  --run-id my-model-llm-frozen --provider-config provider.local.json --arm frozen --initial-from my-model-llm
```

`--reference R2` in place of `--provider-config` runs the simple logit baseline with no model call.
Model runs incur provider charges. The paper reports five Reflect and Frozen pairs per configuration.

## Paper to repository

| In the paper | In this repository |
| --- | --- |
| Reflect / Frozen | `--arm A` / `--arm S` (code-as-policy), `--arm adaptive` / `--arm frozen` (LLM-as-policy) |
| Tables 2, 3, 8 | [`results/paper-v2.json`](results/paper-v2.json), rendered in [results](results/README.md) |
| Nine-model workflow cohort (§4.3) | [`artifacts/workflow-cohort.csv`](artifacts/workflow-cohort.csv) |
| Protocol, fees and budgets (§3, Appendix A.5) | [`configs/paper.json`](configs/paper.json), [`configs/research.json`](configs/research.json) |
| Scoring (§3.4) | [`src/jockeybench/scoring.py`](src/jockeybench/scoring.py), [`src/jockeybench/research/common_scoring.py`](src/jockeybench/research/common_scoring.py) |
| Visible fields (Table 4) | [`src/jockeybench/data/fields.py`](src/jockeybench/data/fields.py) |
| Prompts and tool schemas (Appendix C) | [`src/jockeybench/protocol/specification.py`](src/jockeybench/protocol/specification.py), [`artifacts/minimal-interface-supplement.zip`](artifacts/minimal-interface-supplement.zip) |
| Simple logit baseline | `--reference R2` |

Further reading: [architecture](docs/ARCHITECTURE.md) and the [LLM-as-policy guide](docs/RESEARCH.md).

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

Code, prompts and synthetic tests are under the [MIT License](LICENSE). JRDB data and anything derived from it
remain under each user's own JRDB agreement. See the [notice](NOTICE.md).
