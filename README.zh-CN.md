# JockeyBench: The Racing Analyst's Last Exam

[English](README.md) | 简体中文 · [论文](https://arxiv.org/abs/2610.19589v2) · [项目主页](https://hkust-knowcomp.github.io/JockeyBench/)

JockeyBench 是一个面向 LLM 预测智能体、控制信息泄漏的回放式基准，数据来自 12 年的日本赛马。
智能体要在 10 个比赛日内预测 324 场比赛：证据通过计费工具购买，赔率和专家评分始终不可见，赛果在当日预测全部封存之后才公布。

| 工作流 | 每场比赛由谁决策 | 命令 |
| --- | --- | --- |
| **Code-as-policy** | 智能体编写的 Python 预测程序，每个比赛日后可以修订 | `jockeybench code-as-policy` |
| **LLM-as-policy** | 每场一次新的 LLM 调用，证据由智能体编写、可修订的采集计划提供 | `jockeybench llm-as-policy` |

每条 **Reflect** 运行（每日修订）都配有一条 **Frozen** 对照，始终使用同一个初始程序或初始计划。

## 快速开始

macOS 或 Linux 上的 Python 3.13；Windows 通过 [WSL2](docs/WINDOWS.md) 运行。
Ubuntu 需先执行 `sudo apt-get install bubblewrap libseccomp2 libarchive-tools lsof build-essential`。

```bash
git clone https://github.com/HKUST-KnowComp/JockeyBench.git && cd JockeyBench
python3.13 -m venv .venv && source .venv/bin/activate
pip install -r requirements-lock.txt && pip install --no-build-isolation --no-deps -e .
jockeybench demo
```

`demo` 不到一分钟就在合成比赛上跑完整个流程：购买证据、沙箱内执行程序、封存预测、打分、投注结算和两种审计。
它不需要数据、API key 或模型。

想在同样的合成比赛上试自己的模型，填写一个支持工具调用的 OpenAI 兼容接口即可（[限制](docs/RUNNING.md)）：

```bash
cp configs/provider.example.json provider.local.json   # 修改接口、模型和价格
export JOCKEYBENCH_API_KEY=...
jockeybench code-as-policy --config demo/code-as-policy.json run --run-id my-model --provider-config provider.local.json
```

## 在真实比赛上评测模型

JRDB 数据受许可限制，本仓库不分发。有自己的订阅时：

1. 用自己的归档构建数据库：[docs/DATA.md](docs/DATA.md)。
2. 先跑 Reflect，再跑对应的 Frozen：[docs/RUNNING.md](docs/RUNNING.md)。

```bash
touch .experiment-host   # 标记允许读取真实数据的目录
export JRDB_SOURCE="$PWD/data/private/expanded.sqlite" JRDB_RUNS="$PWD/runs"
jockeybench code-as-policy --arm A run --run-id my-model --provider-config provider.local.json
jockeybench code-as-policy --arm S run --run-id my-model-frozen --provider-config provider.local.json --initial-from my-model
```

默认参数就是论文协议。论文中每个配置报告五对这样的运行。

## 结果

Table 2 的前几行（code-as-policy，五次运行的均值）。完整的 29 个配置和两种工作流的对比见 [results](results/README.md)。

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

| 论文内容 | 对应命令 | 需要 |
| --- | --- | --- |
| Table 2、3、8、13、14 及标准误和 Holm 检验 | `python scripts/check_results.py`，由 [results](results/README.md) 中的逐条运行重算 | 无 |
| 简单 logit 与均匀预测参考 | `jockeybench code-as-policy run --run-id R2 --reference R2`（或 `R0`） | JRDB |
| 离线基线与市场参考（Table 6） | `jockeybench analyze baselines --features F18 FAGENT FV5` | JRDB |
| Kelly 与平注 WIN 结算 | `jockeybench analyze settle --run-id my-model` | JRDB |
| 新模型，任一工作流 | 上面的命令 | JRDB 和模型接口 |
| GPT、Claude、Gemini 各行 | 无法运行：对应的客户端适配器没有发布 | – |

每个配置使用的客户端、已下线的模型和可能产生差异的地方，见 [docs/REPRODUCING.md](docs/REPRODUCING.md)。

## 仓库结构

| 路径 | 内容 |
| --- | --- |
| [`src/jockeybench/`](src/jockeybench) | 基准代码；模块划分和协议见 [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) |
| [`configs/`](configs) | 论文协议、小规模冒烟配置和接口配置示例 |
| [`prompts/`](prompts) | 论文中智能体读到的提示词和工具定义（附录 C） |
| [`results/`](results) | 逐条运行的汇总值和论文表格 |

## 引用与许可

BibTeX 见[英文 README](README.md#citation)。代码、提示词和测试采用 [MIT 许可](LICENSE)；JRDB 数据及其衍生内容受各使用者
与 JRDB 的协议约束，见[声明](NOTICE.md)。
