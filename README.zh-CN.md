# JockeyBench

[English](README.md) | 简体中文

论文 **JockeyBench: The Racing Analyst's Last Exam** 的代码
（[arXiv:2610.19589v2](https://arxiv.org/abs/2610.19589v2) · [项目主页](https://hkust-knowcomp.github.io/JockeyBench/)）。

JockeyBench 是一个基于 12 年日本赛马数据、控制信息泄漏的回放式基准。智能体要在 10 个比赛日内预测 324 场比赛。
市场赔率和专家评分不提供给智能体，证据需要通过计费工具购买，赛果在当日预测封存之后才发布。

| 工作流 | 每场比赛由谁决策 | 命令 |
| --- | --- | --- |
| **Code-as-policy** | 智能体编写的 Python 预测程序，每个比赛日后可以修订 | `jockeybench code-as-policy` |
| **LLM-as-policy** | 每场一次新的 LLM 调用，所用证据由智能体编写并可修订的采集计划提供 | `jockeybench llm-as-policy` |

每条 **Reflect** 轨迹（每日修订）都配有一条 **Frozen** 对照：在相同比赛上始终使用该智能体自己的初始程序或初始计划。

## 结果

Table 2 的前几行（code-as-policy，五次运行的均值）。完整的 29 行和两种工作流的对比见 [results](results/README.md)。

| 模型 | 每场净分 | Log gain | Top-1 % | Kelly % | 平注 WIN % |
| --- | ---: | ---: | ---: | ---: | ---: |
| GPT-6-Astra | +61.3 | 0.523 | 30.0 | −3.2 | −7.8 |
| GPT-6.1-Sol | +59.5 | 0.525 | 28.5 | −12.4 | −10.9 |
| Gemini 4 Argon | +54.2 | 0.471 | 27.4 | −22.8 | −16.9 |
| Claude Opus 5.5 | +53.1 | 0.453 | 27.5 | −21.2 | −13.1 |
| GPT-6.1-Terra | +52.6 | 0.460 | 26.9 | −22.6 | −16.5 |
| *大样本 logit 基线* | – | 0.462 | 25.3 | −32.8 | −25.0 |
| *收盘市场* | – | 0.757 | 34.0 | – | −19.4 |

按含 20% 抽水的官方派彩结算，没有任何配置盈利。

## 可以复现什么

JRDB 数据受许可限制，本仓库不分发，因此复现分为三个层次。

| 层次 | 需要 | 得到 |
| --- | --- | --- |
| 1. 核对论文数字 | 无 | Table 2、3、8 背后的汇总值：[`results/paper-v2.json`](results/paper-v2.json) |
| 2. 运行框架 | Python 3.13 | 在合成数据上跑通完整流程：`pytest` |
| 3. 评测一个模型 | 自己的 JRDB 订阅和模型接口 | 同样 324 场比赛上的一行新结果 |

模型输出不是确定性的，新下载的 JRDB 数据也可能与我们的不同，所以第 3 层得到的是可比较的分布，不是逐条相同的轨迹。
可能产生差异的地方见[复现说明](docs/REPRODUCING.md)。

## 安装

macOS 或 Linux 上的 Python 3.13。Windows 通过 [WSL2](docs/WINDOWS.md) 运行。
Ubuntu 需先执行 `sudo apt-get install bubblewrap libseccomp2 libarchive-tools lsof build-essential`。

```bash
python3.13 -m venv .venv
.venv/bin/pip install -r requirements-lock.txt
.venv/bin/pip install --no-build-isolation --no-deps -e .
.venv/bin/pytest
```

测试使用合成数据，不调用任何模型。

## 评测一个模型

1. **构建数据库。** 用自己的账号下载 JRDB 归档并导入，步骤见[数据说明](docs/DATA.md)。
2. **描述模型接口。** 为任意支持工具调用的 OpenAI 兼容接口写一个 `provider.local.json`，字段见[模型说明](docs/MODELS.md)。
3. **运行两个臂。** 读取真实数据的命令只在含有 `.experiment-host` 文件的检出目录中运行，该文件是防止误触真实数据的本地标记。

```bash
touch .experiment-host
export JRDB_SOURCE="$PWD/data/private/expanded.sqlite" JRDB_RUNS="$PWD/runs"

# Code-as-policy：先跑 Reflect，再从同一个初始程序跑 Frozen
.venv/bin/jockeybench code-as-policy --config configs/paper.json --arm A run \
  --run-id my-model --provider-config provider.local.json
.venv/bin/jockeybench code-as-policy --config configs/paper.json --arm S run \
  --run-id my-model-frozen --provider-config provider.local.json --initial-from my-model

# LLM-as-policy：先跑 Reflect，再从同一个初始计划跑 Frozen
.venv/bin/jockeybench llm-as-policy --config configs/research.json run \
  --run-id my-model-llm --provider-config provider.local.json --arm adaptive
.venv/bin/jockeybench llm-as-policy --config configs/research.json run \
  --run-id my-model-llm-frozen --provider-config provider.local.json --arm frozen --initial-from my-model-llm
```

把 `--provider-config` 换成 `--reference R2` 即运行简单 logit 基线，不调用模型。
调用模型会产生接口费用。论文中每个配置报告五对 Reflect 与 Frozen 轨迹。

## 论文与仓库的对应

| 论文中 | 仓库中 |
| --- | --- |
| Reflect / Frozen | `--arm A` / `--arm S`（code-as-policy），`--arm adaptive` / `--arm frozen`（LLM-as-policy） |
| Table 2、3、8 | [`results/paper-v2.json`](results/paper-v2.json)，渲染后的表格见 [results](results/README.md) |
| 九模型工作流对比队列（§4.3） | [`artifacts/workflow-cohort.csv`](artifacts/workflow-cohort.csv) |
| 协议、费率与预算（§3，附录 A.5） | [`configs/paper.json`](configs/paper.json)、[`configs/research.json`](configs/research.json) |
| 评分（§3.4） | [`src/jockeybench/scoring.py`](src/jockeybench/scoring.py)、[`src/jockeybench/research/common_scoring.py`](src/jockeybench/research/common_scoring.py) |
| 可见字段（Table 4） | [`src/jockeybench/data/fields.py`](src/jockeybench/data/fields.py) |
| 提示词与工具定义（附录 C） | [`src/jockeybench/protocol/specification.py`](src/jockeybench/protocol/specification.py)、[`artifacts/minimal-interface-supplement.zip`](artifacts/minimal-interface-supplement.zip) |
| 简单 logit 基线 | `--reference R2` |

延伸阅读：[架构](docs/ARCHITECTURE.md)、[LLM-as-policy 说明](docs/RESEARCH.md)。

## 引用

BibTeX 见[英文 README](README.md#citation)。

## 许可

代码、提示词和合成测试采用 [MIT 许可](LICENSE)。JRDB 数据及其衍生内容仍受各使用者与 JRDB 的协议约束，见[声明](NOTICE.md)。
