# 更新记录 / Changelog

## [v1.16.0] - 2026-12-27

- 接通主控和 11 个专科入口，核对实际调用、返回列、原件位置和角色任务。 / Trace all 12 entries to their actual return values, source locations and scoped checks.
- 接入 23 项按行为计算的复核结果。按原件组撤回时核对任务替换和联合规则变化。 / Compute 23 action-level review outputs and trace changed rule and task sets under source withdrawal.
- 修复文书定位字段丢失、错误条号和零预算仍查询的问题。 / Restore documentary locators, reject malformed article numbers and respect zero lookup budgets.
- 可按需导出离线人审时间线、页签核对和独立 Word 正文修订副本。 / Export an optional offline timeline, pinpoint checks and separate Word text revisions.

- 对具名文书的收件与提交逐条核对，追踪同源撤回影响，保留冲突与未知例外。 / Trace document-specific record matches, shared-origin withdrawals, conflicts and unknown exceptions.
- 修正增补条号和三处旧入口，增加版本区间、引文指纹与只读 Word 修订视图。 / Correct amendment locators and three entry instructions. Add version windows, citation fingerprints and read-only Word revision views.

## [v1.15.1] - 2026-12-27

- 从同一文书的裁判主文核对受理费与费用负担，识别被重复水印和页码隔开的主文标题。缴费、退费、送达与生效分别待证。 / Read fee terms from a linked disposition across verified page breaks. Payment, refunds, service and legal effect still require separate evidence.
- 核对同一原件的页序、案号与来源。同一行为经整件和分片多次引用，只计一次。 / Match page order, docket and source. Count one underlying action once across full-document and page references.
- 分开法院记载、当事人陈述和不同日期。缺少原始记录时保留核查事项，未核身份和权限不自动承接。 / Preserve distinct court records, party statements and dates. Unresolved attribution and authority remain open.
- 按角色逐项追踪条件选项的增减，识别总数不变的替换。仅有来源关联时保留空权重。 / Track added and removed options by role, including equal-count replacements. Source links alone carry no numerical weight.
- 固定无序法源集合的遍历顺序，使相同依赖的复核结果可重现。扩展公开源码的隐私检查。 / Stabilize unordered authority references for reproducible checks and extend public-source privacy checks.

## [v1.15.0] - 2026-12-26

- 原有先天动态主控内接通案号、程序阶段、管辖范围、卷宗批次、证据和责任路径；依据原始材料区分程序承接、文书引用及待核关系。 / Connected docket intake, procedural scope, dossier batches, evidence and responsibility within the existing controller.
- 规范原件登记、页段归属、同源去重、相反陈述、有限覆盖和待核材料；已有可核范围参与计算，未知资料不冒充事实。 / Improved source registration, page provenance, deduplication, conflicting reports and explicit coverage gaps; verified input is computed within its supported scope.
- 法律名称、具体版本、条款、监督渠道、配套解释与官方入口按需反查；公职及军队等治理主体在具备来源的条件下并行展开法定责任与党员情景下的纪律监督，不认定未经证实的身份或责任。 / Added lightweight authority lookup and conditional oversight analysis without unverified identity or liability findings.
- 计算依据、证据、法律和现实条件可从各分支逆查；在同一主控内对实际变化的依赖进行动态重算，保留未知条件和用户最终判断权。 / Trace computation, evidence, law and real-world conditions; recompute affected dependencies while preserving unresolved conditions and user judgment.
- 优化实际运行中的原件复验、完整结果写出及多模型资源占用，保留原始输出和证据路径。 / Improved original-file revalidation, full-result serialization and multi-model resource use without dropping source records or paths.
- 本次冻结匿名候选 1,096 项离线回归全过；保留原有12个技能入口，MIT免费开源。 / The frozen anonymous candidate passed 1,096 offline regression tests; the 12 skill entry points and MIT license remain in place.

## [v1.14.0] - 2026-11-30

- 发布完整 Python 引擎基线：134 个文件、1,369 个函数、22 个核心脚本、55 个测试文件与 12 个技能入口。 / Published the full engine baseline with 134 files, 1,369 functions, 22 scripts, 55 test files and 12 skill entry points.
- 在 `main` 推送与 PR 上执行 GitHub Actions CI：依赖安装、隐私及冻结文案审计、离线全量回归。 / Added CI gates for dependency installation, privacy and frozen public copy, and the full offline suite on pushes and pull requests.
- 完善中英双语 README、MIT 许可证、三类 Issue 表单、贡献流程与私密安全反馈政策。 / Completed the bilingual README, MIT license, three issue forms, contribution guide and security policy.

- 从二审及上级法院审判长视角倒查请求、原卷定位及最强维持理由。 / Trace the requested relief to the record and test the strongest grounds for upholding the decision.
- 分项核准代理资格、专门管辖与案由、正卷查阅与法院调卷、裁定上诉与审判监督。 / Review representation, specialized jurisdiction, access to court records and routes for challenging rulings.
- 逐段保留决定性事实、法定要件与责任，证据索引保留原文与页码。 / Keep decisive facts and legal grounds in the argument, with source passages and page references in the evidence index.

## 2026-11-30 · 公开仓库 / Public repository

- 建立公开仓库，以 MIT 许可证提供项目，官网为 [AstraWei](https://astrawei.com)。 / Opened the public repository under the MIT License.
- 按实际 Python 源码编写双语导览，并开放程序缺陷、规则勘误和功能建议三类 Issue 表单。 / Documented the verified Python source layout and added issue forms for bugs, rule corrections and feature requests.
