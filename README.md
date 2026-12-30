# 见薇知著

[![CI](https://github.com/aster-prog/jianwei-zhizhu/actions/workflows/ci.yml/badge.svg)](https://github.com/aster-prog/jianwei-zhizhu/actions/workflows/ci.yml) [![Release](https://img.shields.io/github/v/release/aster-prog/jianwei-zhizhu)](https://github.com/aster-prog/jianwei-zhizhu/releases)

[![AstraWei butterfly](assets/astrawei-butterfly.svg)](https://astrawei.com/?utm_source=github&utm_medium=referral&utm_campaign=jianwei_v1151&utm_content=readme_butterfly)

[**AstraWei Open Source** · astrawei.com](https://astrawei.com/?utm_source=github&utm_medium=referral&utm_campaign=jianwei_v1151&utm_content=readme_home) · MIT

诉讼辅助：核卷审证、辨责择诉、辅助成文。

依原卷核事实、审证据、辨职权、明责任，辅助程序攻防及诉讼文书。

**维护状态 / Maintenance status** · Actively Maintained

**有限来源真实计算 / Verified-scope calculation.** 全部提交来源先登记、验原字节和结构；原件全文尚未核完不阻断独立可核的来源或实际原生可见物理页。`machine_calculation_scope` 保留全源关卡、原始来源与待核内容；`machine_context_intake` 是实际参与计算的核证范围。不可见/OCR候选不作为核证原文。无可确认原行为时仅返回已实际执行的条件导航（`JWZ_SOURCE_ONLY_CONDITIONAL_NAVIGATION_V1`），不产生假定行为、责任或用户判断。 / All supplied sources are registered and their original bytes and structure reviewed first. Unverified material remains pending without cancelling independently verified inputs. Limited-scope results distinguish the full-source receipt from the actual calculation corpus, and an empty original-action root returns conditional navigation only.


Jianwei Zhizhu is a Python engine and a collection of agent skills for litigation analysis in China. It connects dated events with evidence, authority and responsibility so that a reader can trace a procedural argument back to its source.

**v1.19.0** 一份申请有三项请求，只收到一项答复，另外两项怎么办？现在可以逐项核对什么已经回应、什么还要追问，保留被拒绝和相互矛盾的答复。用[合成样例复算分支并演练部分答复](BRANCH_REVIEW.md)。

```sh
python scripts/live_engine.py --input examples/synthetic-receipt.json --full --review-branches --output review.json
```

Replay the branches behind each check. The [offline walkthrough](BRANCH_REVIEW.md) shows how a partial reply changes one item while the other requests stay open. No model weights or cloud account are required.

主入口按需返回公开法名检索与匿名行为顺序图。三个服务默认关闭，可单独或组合调用。原有阅卷及收件记录回查原句。授权被否定、撤销或来源标识不符时，相关记录保留待核。其他有独立依据的批次继续核对。

[当时处境与竞争解释](PERSPECTIVES.md)按人核查事前记录和相反证据。程序复核重新开启、任务等量替换及其影响分支可回查。逐项查看 12 个入口实际读到的结果。撤去同一来源的多份副本后，可追查哪些核对任务增加、取消或被替换。详见[技能与复核路径](SKILL_PATHS.md)、[送达样例](RECORD_REVIEW.md)和[更新记录](CHANGELOG.md)。

[Check the information available to each actor](PERSPECTIVES.md). Trace the records consumed by each specialist and see which checks change when an entire source group is withdrawn. See the [review paths and local export](SKILL_PATHS.md) and the [service record example](RECORD_REVIEW.md).

## 按需调用外部服务 / Optional services

```sh
python3 scripts/live_engine.py --input examples/synthetic-case.json --full --service lawbotter --service wjorg-legal --public-law 中华人民共和国民法典 --service vgraph --output result.json
```

服务参数独立于官方法源抓取开关。法律服务只接收内置公开法名及检索参数。VGraph 仅接收前 20 个行为的顺序编号，按 `full_zero_root_action_ids` 在本地对应，省略数量为 `ledger_count - shown`。仅在用户明确要求时选用，离线时省略全部服务参数。材料受阻或仅有条件导航时不发出请求。

Inspect `claimant_terminal_delivery.external_service_results.services` for independent call status, trace, untrusted search text or PNG, and SHA-256. A failed call leaves local analysis intact. An effective date conflict requires official verification. A null conflict flag means fewer than two reported dates. External results never determine facts, legal status or responsibility.

## Python 引擎源码目录 / Python engine source tree

v1.19.0 含 12 个技能入口，所有入口共用同一份原始行为账。 / All 12 skill entries share the original action ledger in v1.19.0.

| 路径 / Path | 用途 / Purpose |
| --- | --- |
| `scripts/live_engine.py` | 读取 JSON 输入并运行分析的命令行入口 / JSON-input command-line entry point |
| `scripts/review_packet.py` | 离线导出审阅时间线和可选的 Word 正文修订副本 / Local review timeline and optional detached Word text comparison |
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
