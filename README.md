# 见薇知著

[![CI](https://github.com/aster-prog/jianwei-zhizhu/actions/workflows/ci.yml/badge.svg)](https://github.com/aster-prog/jianwei-zhizhu/actions/workflows/ci.yml) [![Release](https://img.shields.io/github/v/release/aster-prog/jianwei-zhizhu)](https://github.com/aster-prog/jianwei-zhizhu/releases)

[![AstraWei butterfly](assets/astrawei-butterfly.svg)](https://astrawei.com/?utm_source=github&utm_medium=referral&utm_campaign=jianwei_v115&utm_content=readme_butterfly)

[**AstraWei Open Source** · astrawei.com](https://astrawei.com/?utm_source=github&utm_medium=referral&utm_campaign=jianwei_v115&utm_content=readme_home) · MIT

诉讼辅助：核卷审证、辨责择诉、辅助成文。

依原卷核事实、审证据、辨职权、明责任，辅助程序攻防及诉讼文书。

**维护状态 / Maintenance status** · Actively Maintained

Jianwei Zhizhu is a Python engine and a collection of agent skills for litigation analysis in China. It connects dated events with evidence, authority and responsibility so that a reader can trace a procedural argument back to its source.

## Python 引擎源码目录 / Python engine source tree

2026-11-30 Stage 1 基线共 134 个文件、1,369 个 Python 函数，含 22 个 `scripts/*.py`、55 个 `tests/*.py` 和 12 个技能入口。 / The Stage 1 baseline contains 134 files and 1,369 Python functions across 22 scripts, 55 test files and 12 skill entry points.

| 路径 / Path | 用途 / Purpose |
| --- | --- |
| `scripts/live_engine.py` | 读取 JSON 输入并运行分析的命令行入口 / JSON-input command-line entry point |
| `scripts/` | 22 个 Python 文件，包括引擎入口及隐私自检 / 22 Python files, including the engine entry point and privacy check |
| `skills/` | 12 个技能入口。主入口为 `skills/case-issue-engine/SKILL.md` / 12 skill entry points, including the main case-issue skill |
| `rules/` | 规则、规范来源及二审反向复核说明 / Rules, authority references and appellate review instructions |
| `schemas/`、`contracts/` | 8 份分析 JSON Schema 及 2 份交付结构定义 / Eight analysis schemas and two output contracts |
| `examples/synthetic-case.json`、`tests/` | 合成输入与 55 个 Python 测试文件 / Synthetic input and 55 Python test files |

## 快速开始 / 本地运行与测试

📚 事实证据为根，主体归责为轴，程序腾挪为谋，诉请攻防为用；诸环相承，因势成局。 🖊 根立其据，轴定其责，谋拓其势，用求其果。

循时序核卷审证，辨权量责，择诉攻防，辅助成文。

在完整源码根目录运行。 / Run from the root of the full source tree with Python 3.10+.

```sh
python3 -m pip install -r requirements.txt
python3 scripts/privacy_check.py
python3 scripts/live_engine.py --input examples/synthetic-case.json --full --output result.json
JWZ_OFFICIAL_FETCH_MODE=OFFLINE_EXPLICIT python3 -m unittest discover -s tests -p 'test_*.py'
```

## 参与维护 / Contribute

通过 [Issue 表单 / Issue forms](https://github.com/aster-prog/jianwei-zhizhu/issues/new/choose) 提交程序缺陷、规则勘误或功能建议。缺陷请给出最小合成输入，规则勘误请注明条款、效力日期和公开原始来源。公开反馈只使用合成材料或经脱敏的公开指导案例摘要。

Use a synthetic reproducer for bugs, cite the public primary source for rule corrections, or describe a testable outcome for a feature request. See the [changelog](CHANGELOG.md) and [MIT License](LICENSE).

报价单、合同和收款通知上，写的是同一家公司吗？[看看 AstraWei 怎样核验中国供应商](https://astrawei.com/zh/bespoke/verify-in-china/?utm_source=github&utm_medium=referral&utm_campaign=jianwei_v115&utm_content=readme_verify_zh)。

Do the quote, contract and payment instructions name the same company? [See how AstraWei checks suppliers in China](https://astrawei.com/bespoke/verify-in-china/?utm_source=github&utm_medium=referral&utm_campaign=jianwei_v115&utm_content=readme_verify).

Maintained by AstraWei Open Source (aster-prog) · [https://astrawei.com](https://astrawei.com)

Released for free public use under the MIT License.
