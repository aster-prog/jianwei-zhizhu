# 见薇知著

[![CI](https://github.com/aster-prog/jianwei-zhizhu/actions/workflows/ci.yml/badge.svg)](https://github.com/aster-prog/jianwei-zhizhu/actions/workflows/ci.yml) [![Release](https://img.shields.io/github/v/release/aster-prog/jianwei-zhizhu)](https://github.com/aster-prog/jianwei-zhizhu/releases)

[![AstraWei butterfly](assets/astrawei-butterfly.svg)](https://astrawei.com/?utm_source=github&utm_medium=referral&utm_campaign=jianwei_v1151&utm_content=readme_butterfly)

[**AstraWei Open Source** · astrawei.com](https://astrawei.com/?utm_source=github&utm_medium=referral&utm_campaign=jianwei_v1151&utm_content=readme_home) · MIT

诉讼辅助：核卷审证、辨责择诉、辅助成文。

依原卷核事实、审证据、辨职权、明责任，辅助程序攻防及诉讼文书。

**维护状态 / Maintenance status** · Actively Maintained

**有限来源真实计算 / Verified-scope calculation.** 全部提交来源先登记、验原字节和结构；原件全文尚未核完不阻断独立可核的来源或实际原生可见物理页。`machine_calculation_scope` 保留全源关卡、原始来源与待核内容；`machine_context_intake` 是实际参与计算的核证范围。不可见/OCR候选不作为核证原文。无可确认原行为时仅返回已实际执行的条件导航（`JWZ_SOURCE_ONLY_CONDITIONAL_NAVIGATION_V1`），不产生假定行为、责任或用户判断。 / All supplied sources are registered and their original bytes and structure reviewed first. Unverified material remains pending without cancelling independently verified inputs. Limited-scope results distinguish the full-source receipt from the actual calculation corpus, and an empty original-action root returns conditional navigation only.


Jianwei Zhizhu is a Python engine and a collection of agent skills for litigation analysis in China. It connects dated events with evidence, authority and responsibility so that a reader can trace a procedural argument back to its source.

**v1.15.1** · 文书摘要漏掉费用负担时，可从有明确出处的裁判主文继续核对。系统分别列出费用负担与实际付款记录，并保留相反陈述。详见[更新记录](CHANGELOG.md)。

If a summary omits a cost order, the engine can check the operative text of the linked decision. It keeps the order, payment records and conflicting accounts separate. See the [changelog](CHANGELOG.md).

开发版可用[送达对照样例与计算说明](RECORD_REVIEW.md)复查原件、否定词、同源撤回和法条版本。 / The development build includes [reproducible receipt and source-dependency checks](RECORD_REVIEW.md).

## Python 引擎源码目录 / Python engine source tree

v1.15.1 源码共 189 个文件、2,204 个 Python 函数，含 43 个 `scripts/*.py`、80 个 `tests/*.py` 和 12 个技能入口。 / The v1.15.1 source contains 189 files and 2,204 Python functions across 43 scripts, 80 test files and 12 skill entry points.

| 路径 / Path | 用途 / Purpose |
| --- | --- |
| `scripts/live_engine.py` | 读取 JSON 输入并运行分析的命令行入口 / JSON-input command-line entry point |
| `scripts/` | 引擎、原件复查、权重计算及隐私自检 / Engine, source review, dependency measurements and privacy checks |
| `skills/` | 12 个技能入口。主入口为 `skills/case-issue-engine/SKILL.md` / 12 skill entry points, including the main case-issue skill |
| `rules/` | 规则、规范来源及二审反向复核说明 / Rules, authority references and appellate review instructions |
| `schemas/`、`contracts/` | 8 份分析 JSON Schema 及 4 份交付结构定义 / 8 analysis schemas and 4 output contracts |
| `examples/synthetic-case.json`、`tests/` | 合成输入与回归测试 / Synthetic inputs and regression tests |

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

原件 PDF 与图像适配依赖 PyMuPDF、Pillow；本仓库自有源码仍为 MIT，第三方依赖遵循其各自许可（PyMuPDF 为 AGPL-3.0 或商业许可）。Tesseract 及相应语言包可选；缺少时如实记录 OCR 不可用，不将候选文字当作已核原文。

The native PDF and image adapters use PyMuPDF and Pillow. This repository’s own source remains MIT-licensed; dependencies retain their respective licenses (PyMuPDF: AGPL-3.0 or commercial license). Tesseract and relevant language packs are optional; unavailable OCR is reported, and OCR candidates are never treated as verified source text.

## 参与维护 / Contribute

通过 [Issue 表单 / Issue forms](https://github.com/aster-prog/jianwei-zhizhu/issues/new/choose) 提交程序缺陷、规则勘误或功能建议。缺陷请给出最小合成输入，规则勘误请注明条款、效力日期和公开原始来源。公开反馈只使用合成材料或经脱敏的公开指导案例摘要。

Use a synthetic reproducer for bugs, cite the public primary source for rule corrections, or describe a testable outcome for a feature request. See the [changelog](CHANGELOG.md) and [MIT License](LICENSE).

报价单、合同和收款通知上，写的是同一家公司吗？[看看 AstraWei 怎样核验中国供应商](https://astrawei.com/zh/bespoke/verify-in-china/?utm_source=github&utm_medium=referral&utm_campaign=jianwei_v1151&utm_content=readme_verify_zh)。

Do the quote, contract and payment instructions name the same company? [See how AstraWei checks suppliers in China](https://astrawei.com/bespoke/verify-in-china/?utm_source=github&utm_medium=referral&utm_campaign=jianwei_v1151&utm_content=readme_verify).

我把自己亲历案件时核对卷宗、梳理证据的经验整理成了这款插件，免费开源，分享给大家。

一份旧契抄进三本簿册，能算三份证据吗？读读虚构连载[《城案未结》](https://astrawei.com/zh/culture/law-stories/?utm_source=github&utm_medium=referral&utm_campaign=jianwei_v1151&utm_content=readme_serial_zh)。

I built this free, open-source plugin to share what I learned from reviewing case files and tracing evidence in cases I was personally involved in.

If three registers copy the same deed, how many independent sources do you have? Read the fiction series [*The Unclosed City Case*](https://astrawei.com/culture/law-stories/?utm_source=github&utm_medium=referral&utm_campaign=jianwei_v1151&utm_content=readme_serial).

Maintained by AstraWei Open Source (aster-prog) · [https://astrawei.com](https://astrawei.com/?utm_source=github&utm_medium=referral&utm_campaign=jianwei_v1151&utm_content=readme_maintainer)

Released for free public use under the MIT License.
