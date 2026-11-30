# 见薇知著

诉讼辅助：核卷审证、辨责择诉、辅助成文。

依原卷核事实、审证据、辨职权、明责任，辅助程序攻防及诉讼文书。

**维护状态 / Maintenance status** · Actively Maintained

Jianwei Zhizhu is a Python engine and a collection of agent skills for litigation analysis in China. It connects dated events with evidence, authority and responsibility so that a reader can trace a procedural argument back to its source.

## 源码导览 / Source guide

下表按 v1.14.0 候选源码逐项核对。正式发行版见 [Releases](https://github.com/aster-prog/jianwei-zhizhu/releases)。 / These paths were checked against the v1.14.0 source candidate. Published versions are listed in Releases.

| 路径 / Path | 用途 / Purpose |
| --- | --- |
| `scripts/live_engine.py` | 读取 JSON 输入并运行分析的命令行入口 / JSON-input command-line entry point |
| `scripts/` | 21 个 Python 模块，涵盖事实时序、证据、责任及程序审查 / 21 Python modules for chronology, evidence, responsibility and procedure |
| `skills/` | 12 个技能入口。主入口为 `skills/case-issue-engine/SKILL.md` / 12 skill entry points, including the main case-issue skill |
| `rules/` | 规则、规范来源及二审反向复核说明 / Rules, authority references and appellate review instructions |
| `schemas/`、`contracts/` | 8 份分析 JSON Schema 及 2 份交付结构定义 / Eight analysis schemas and two output contracts |
| `examples/synthetic-case.json`、`tests/` | 合成输入与回归测试 / Synthetic input and regression tests |

## 运行 / Run

在完整源码根目录运行。 / Run from the root of the full source tree with Python 3.10+.

```sh
python -m pip install -r requirements.txt
python scripts/live_engine.py --input examples/synthetic-case.json --full --output result.json
JWZ_OFFICIAL_FETCH_MODE=OFFLINE_EXPLICIT python -m unittest discover -s tests -p 'test_*.py'
```

## 参与维护 / Contribute

通过 [Issue 表单 / Issue forms](https://github.com/aster-prog/jianwei-zhizhu/issues/new/choose) 提交程序缺陷、规则勘误或功能建议。缺陷请给出最小合成输入，规则勘误请注明条款、效力日期和公开原始来源。公开反馈只使用合成材料或经脱敏的公开指导案例摘要。

Use a synthetic reproducer for bugs, cite the public primary source for rule corrections, or describe a testable outcome for a feature request. See the [changelog](CHANGELOG.md) and [MIT License](LICENSE).

Maintained by AstraWei Open Source (aster-prog) · [https://astrawei.com](https://astrawei.com)

Released for free public use under the MIT License.
