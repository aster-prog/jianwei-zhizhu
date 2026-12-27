# 从原件复核到任务变化 / Source and review paths

## 如何复查

在源码目录安装 requirements.txt 中的依赖。以下两个命令均可单独运行。第二个命令会调用同一个主程序，并强制使用离线模式。仅使用合成数据演示。

```sh
python scripts/live_engine.py --input examples/synthetic-receipt.json --full --output result.json
python scripts/review_packet.py --input examples/synthetic-receipt.json --output review.zip
```

打开压缩包内的 review.html 查看记录时间线，展开每项可见来源位置和核查任务。review.json 保留时间、角色、文书、原文位置、缺项与复核结果。可加 `--compare 旧文书ID 新文书ID`，仅对同案同源、版本明确且能相互比较的相邻材料生成 changes.docx。顺序由调用人指定。副本仅比对正文文本，原件不变。图像、印章、排版、表格形态、附件及签名仍应回查原件。文件内可能有敏感信息，按原卷权限存放。

## 计算位置

完整交付中，从 `claimant_terminal_delivery.downstream_branch_basis` 进入下列三级记录。

1. `source_forensic_units` 从机器可读原件回算位置、页序、角色、引语、版本变化和同源分组。整件过不了读取关卡时，独立的原件清单只展示所见层次和缺项。
2. `professional_skill_graph.by_action` 按原始行为执行各项核查。每个 `checkpoint` 保留案、行为、主体、日期、原文及字段摘要。恢复时重新核对正文。无唯一绑定的材料留在缺项内。
3. `skill_conduction` 按运行时调用、返回列、文件指纹和分支绑定复核 12 个入口。通过 `by_branch[branch_id].action_ids` 追至 `by_action` 的任务集合，再查 `specialists`。无行为绑定的分支留空，直接文书复核另列。区际条件未触发、裁判材料缺失、实际执行、部分输入缺失各自记录。没有调用第三方模型的推理服务。

每项任务按行为和主体去重。以撤掉一份同源记录为例，`operators.red_team` 只重算依赖该命题和联合规则的任务，其他任务保持不动。核查增减项时看 `gained_option_ids` 和 `lost_option_ids`。数量相等也可能替换了任务。全体任务和受命题影响的任务分属不同指标。待证的证据强度、主观故意和责任没有数值。不得把初查、再审申请或程序移送当成下一阶段已启动。

## 逐项来源与边界

下表记录公开设计来源和实际本地能力。链接指向上游参考文本。代码复用、第三方依赖和许可单列在 [原件复核说明](RECORD_REVIEW.md)。未分发其他项目的指令文本、权重、案例数据或测试集。外部数据库的专属功能不随本项目提供。方法存在交叉，不应加总为独立模型数量。

### 一、按行为计算的 23 项结果

| 本地结果与参考来源 | 输入与可验证结果 |
| --- | --- |
| [`investigation`](https://github.com/pa1nrui1/legal-skills/blob/5e39b9c30cc66ece89ff64cdafbeddde80c6b507/skills/legal/%E4%BE%A6%E6%9F%A5%E9%98%B6%E6%AE%B5%E8%BE%A9%E6%8A%A4/SKILL.md#L3) | 仅在明确侦查阶段列会见、羁押记录和批捕核查。 |
| [`prosecution`](https://github.com/pa1nrui1/legal-skills/blob/5e39b9c30cc66ece89ff64cdafbeddde80c6b507/skills/legal/%E5%AE%A1%E6%9F%A5%E8%B5%B7%E8%AF%89%E9%98%B6%E6%AE%B5%E8%BE%A9%E6%8A%A4/SKILL.md#L4-L5) | 仅在审查起诉阶段列阅卷、会见等七类材料核查。 |
| [`evidence_plan`](https://github.com/pa1nrui1/legal-skills/blob/5e39b9c30cc66ece89ff64cdafbeddde80c6b507/skills/legal/%E8%B0%83%E6%9F%A5%E5%8F%96%E8%AF%81%E4%B8%8E%E8%AF%81%E6%8D%AE%E7%AE%A1%E7%90%86/SKILL.md#L3) | 按证据 ID 和行为找未绑定来源及缺失条件。 |
| [`evidence_evaluation`](https://github.com/THUYRan/Legal-Skills-Chinese/blob/91545b6b1fadc5928d159a2957d4878e562881e3/skills/evidence-evaluation/SKILL.md#L10) | 按原件组区分正反记录，列撤回所涉及的组。独立性另核。 |
| [`norm_validity`](https://github.com/THUYRan/Legal-Skills-Chinese/blob/91545b6b1fadc5928d159a2957d4878e562881e3/skills/legal-norm-validity-check/SKILL.md#L9) | 检验行为时点、版本窗口、日期重叠及修订缺口。 |
| [`china_law`](https://github.com/THUboran/china-law-mcp/blob/a8e5a0d9c40cd1f8eda6c144c64176dfb4b7ed24/skills/china-law/SKILL.md#L8) | 按完整条号、原文摘要和版本索引回查。款项与适用条件另核。 |
| [`research_sources`](https://github.com/245678000000/pkulaw-deep-research/blob/fb77f2c310d20fa905bfb872d59c39f9731ae1d6/SKILL.md#L3) | 列出仍缺官方原文的请求，保留具体检索对象。不访问付费数据库。 |
| [`chronology`](https://github.com/anthropics/claude-for-legal/blob/4a6c651889c97cc9140580363c73e0eb17379c2b/litigation-legal/skills/chronology/SKILL.md#L13-L14) | 每案分别排序，同日并列，前一已知日期不代表因果关系。 |
| [`claim_chart`](https://github.com/anthropics/claude-for-legal/blob/4a6c651889c97cc9140580363c73e0eb17379c2b/litigation-legal/skills/claim-chart/SKILL.md#L3) | 按行为连接前提、例外、三类责任路径与证据状态。 |
| [`research_start`](https://github.com/anthropics/claude-for-legal/blob/4a6c651889c97cc9140580363c73e0eb17379c2b/legal-clinic/skills/research-start/SKILL.md#L5-L7) | 保留原问题、原主体、原日期和原文摘要的本地检索指针。 |
| [`case_brief`](https://github.com/anthropics/claude-for-legal/blob/4a6c651889c97cc9140580363c73e0eb17379c2b/law-student/skills/case-brief/SKILL.md#L24) | 逐行为列所属案件、原记录和支持状态。未裁断事项不代写认定。 |
| [`research_coach`](https://github.com/harvard-lil/lawskills-hub/blob/f80885a823efe69a5acd83af4a49b700e84c4db8/skills/pro-se/research-coach/SKILL.md#L11) | 按已识别命题返回应查询的具体材料，未分类保留空值。 |
| [`answer_audit`](https://github.com/harvard-lil/lawskills-hub/blob/f80885a823efe69a5acd83af4a49b700e84c4db8/skills/student/exam-answer-eval/SKILL.md#L11) | 区分澄清、可答性、检索范围、相关性、风险和逐句位置。 |
| [`evidence_chronology`](https://github.com/l0cka/legal-skills/blob/e7076d6c885ddb9a7a548c761cb049e095b539a0/plugins/legal-skills/skills/build-evidence-chronology/SKILL.md#L19-L20) | 分列行为与制作日期，只有日精度足够才算相差天数。 |
| [`inconsistencies`](https://github.com/l0cka/legal-skills/blob/e7076d6c885ddb9a7a548c761cb049e095b539a0/plugins/legal-skills/skills/map-evidence-inconsistencies/SKILL.md#L22-L23) | 对照同源内部、跨视图及正反冲突。 |
| [`red_team`](https://github.com/l0cka/legal-skills/blob/e7076d6c885ddb9a7a548c761cb049e095b539a0/plugins/legal-skills/skills/red-team-evidence/SKILL.md#L3) | 撤回一个来源组，重算受影响的行为、联合条件和任务。 |
| [`deadline_basis`](https://github.com/l0cka/legal-skills/blob/e7076d6c885ddb9a7a548c761cb049e095b539a0/plugins/legal-skills/skills/verify-deadline-basis/SKILL.md#L3) | 列触发事项、送达效力、规则、例外、日历等缺口。 |
| [`foreign_law`](https://github.com/LegalQuants/lq-skills/blob/884cf402949981ca2a4afb8ff88f19337005eecf/skills/foreign-law-research/SKILL.md#L9) | 按已触发的案件法域核查入口与当地原件，未认定实体准据法。 |
| [`file_analysis`](https://github.com/LegalQuants/lq-skills/blob/884cf402949981ca2a4afb8ff88f19337005eecf/skills/case-file-analyzer/SKILL.md#L3) | 列同案文书及定位数量，未知案号不能充当同案证明。 |
| [`text_provenance`](https://github.com/LegalQuants/lq-skills/blob/884cf402949981ca2a4afb8ff88f19337005eecf/skills/text-provenance/SKILL.md#L25) | 回连逐句位置、原文指纹与语境。近似结果只作核查线索。 |
| [`intake`](https://github.com/lawdroidAI/legal-aid-plugin/blob/013d6139d56fc2be174efb75fa9a4b809fb444c5/skills/client-intake/SKILL.md#L10) | 按原行为保留主体、时间、来源，不自动决定受理。 |
| [`deadlines`](https://github.com/lawdroidAI/legal-aid-plugin/blob/013d6139d56fc2be174efb75fa9a4b809fb444c5/skills/deadlines/SKILL.md#L4) | 显示候选触发日，不把开庭间隔或材料日期算成法定截止日。 |
| [`transfer`](https://github.com/lawdroidAI/legal-aid-plugin/blob/013d6139d56fc2be174efb75fa9a4b809fb444c5/skills/case-transfer/SKILL.md#L5-L7) | 保留具名移送或前后案联系，收到与启动须有独立记录。 |

### 二、原件、文本及人审输出

下列各条按审阅工序合并在同一个主控及可选导出器中。引用格式覆盖有限，外文案名及页签只在提交材料内定位，无公开数据库真实性背书。

| 参考方法 | 本地落点 |
| --- | --- |
| [S01 docx-track-changes](https://github.com/digitalbazaar/docx-track-changes-skill/blob/50f908b92c9a6697a0e622bd1a714a6b042924fc/SKILL.md#L8-L14) | review_word 的纯文本修订副本 |
| [S02 skill-provenance](https://github.com/snapsynapse/skill-provenance/blob/1885564651891be2e6eabbf063ad64424cf108fc/skill-provenance/SKILL.md#L1-L6) | 交付文件、定义与调用指纹 |
| [S03 LegalQuants cite-check](https://github.com/LegalQuants/lq-plugin-oss/blob/fa5a6681dc3cc9a08fa9ed48a5fd213057edafa0/skills/litigation/cite-check/SKILL.md#L1-L4) | 来源位置、引用检查及漏项分列 |
| [S04 evidence-provenance](https://github.com/Sathvikar01/Agent-engineering-skills/blob/98b18965bcad86869e990c3914bbdf48d7a88dec/evidence-provenance/SKILL.md#L6-L12) | 原件、视图、定位与变换记录 |
| [S05 claims-verifier](https://github.com/SkillMedev/skills/blob/97a13607d669157a4a16d5ba79b77f208319f7b9/skills/claims-verifier/SKILL.md#L4-L10) | 逐命题正反与未知状态 |
| [S06 source-intake-pipeline](https://github.com/hyderhusainarastu/source-intake-pipeline/blob/dd1c9f1e65271fa1c068dba52348609563b34f0d/SKILL.md#L4-L10) | 原件清单与计算范围分离 |
| [S07 OKF](https://github.com/israelsaba/okf-skill/blob/fddc1da7c1cedc63e233e5194321fd215aa09182/SKILL.md#L11-L17) | checkpoint 与离线审阅包 |
| [docx-trackdiff](https://github.com/stephenlzc/docx-trackdiff/blob/main/SKILL.md#L1-L5) | Word 接受和拒绝视图、修订回放 |
| [docx-review](https://github.com/drpedapati/sciclaw/blob/main/skills/docx-review/SKILL.md#L3-L9) | 正文文字差异与独立副本 |
| [Anti-Autoresearch evidence-ledger](https://github.com/wanshuiyin/Anti-Autoresearch/blob/main/skills/evidence-ledger/SKILL.md#L4-L10) | 单一来源记录与父子容器追溯 |
| [LangExtract](https://github.com/google/langextract/blob/main/skills/langextract-usage/SKILL.md#L2-L8) | 精确位置和角色复核，不用模型抽取补空 |
| [pdf-ocr-feedback](https://github.com/tokenbender/agent-guides/blob/main/claude-skills/pdf-ocr-feedback/SKILL.md#L2-L8) | 逐页原生文本与 OCR 候选分列 |
| [PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR/blob/main/skills/paddleocr-doc-parsing/SKILL.md#L1-L6) | 仅复核已提供的格坐标、页面区域和视图，未加载上游视觉模型 |
| [claim-grounding](https://github.com/fkguo/nullius/blob/main/skills/claim-grounding/SKILL.md#L1-L3) | 逐条比对内容与引文 |
| [stage-wise legal relationship chart](https://github.com/tonyzheng2077/stage-wise-legal-relationship-chart/blob/main/SKILL.md#L1-L3) | 分案角色和阶段变化记录 |
| [pdf-extraction](https://github.com/Robo-Meritage/Claudeskills/blob/main/skills-hub/pdf-extraction/SKILL.md#L2-L8) | 本地 PDF 页序与可见文本范围，表格缺项待核 |
| [differentiate-same-name-individuals](https://github.com/jeremylongworth-source/AgentInvestigate/blob/main/skills/06-identity-entity-timeline-analysis/differentiate-same-name-individuals/SKILL.md#L1-L3) | 同名不同 ID 仍分列 |
| [resolve-entity-contradiction](https://github.com/jeremylongworth-source/AgentInvestigate/blob/main/skills/06-identity-entity-timeline-analysis/resolve-entity-contradiction/SKILL.md#L1-L3) | 同人不同阶段的角色集合变化 |
| [identify-evidence-contradiction](https://github.com/jeremylongworth-source/AgentInvestigate/blob/main/skills/09-investigative-analysis/identify-evidence-contradiction/SKILL.md#L1-L3) | 对立记载与疑似日期矛盾 |
| [US citation verification](https://github.com/rlfordon/us-citation-verification/blob/main/SKILL.md#L1-L3) | 具名引文、近邻指代及冠名核查 |
| [Bates citation verification](https://github.com/CSlawyer1985/legal-skillhub/blob/main/skills/bates-citation-verification/SKILL.md#L1-L4) | 同案页签号段、重复和缺页检查 |
| [mqc-timeline-master](https://github.com/CSlawyer1985/legal-skillhub/blob/main/skills/mqc-timeline-master/SKILL.md#L4-L10) | 离线时间线保留原始证据指针 |
| [legal-process-visualizer](https://github.com/HarrySongLM/legal_process_visualizer-skill/blob/main/SKILL.md#L1-L3) | 可展开的 HTML 时间线与 JSON 程序节点 |

### 三、专业模型常见错误的 23 项防护方法

按任务拆分方法，不运行上游模型或复用它们的评测分数。编号只用于对照研究顺序。

| 方法 | 本地实现范围 |
| --- | --- |
| [N01 cn-law-hub](https://github.com/ZongziForu/cn-law-hub/blob/8a62d5cbec94489dcb7a661dd0df411742a2a1e2/SKILL.md#L70-L76) | 完整条号和增补序号解析 |
| [N02 chinese-law-vector-codex-skill](https://github.com/Elysia4/chinese-law-vector-codex-skill/blob/f6804396996cdbd438bfa505346b86d05345f4fc/SKILL.md#L132-L138) | 条文索引与原文指纹对比 |
| [N03 Just Laws](https://github.com/ImCa0/just-laws/blob/36f115b5c9f5e386632eacaf47b47f4f3e8045dd/README.md#L42-L48) | 指定法名、条号与版本联合定位 |
| [N04 LawVM](https://github.com/eliask/lawvm/blob/e8e77a3fc03987bd536b04671bc206e6dac75f59/README.md#L5-L11) | 版本时间窗与重叠告警，未重演完整修法史 |
| [N05 context-degradation](https://github.com/muratcankoylan/Agent-Skills-for-Context-Engineering/blob/0129d834c3f03effb7567ab54560ab67c5aa4048/skills/context-degradation/SKILL.md#L20-L26) | 原始段落、说话者、否定和引语范围回查 |
| [N06 compaction-control-profiling](https://github.com/muratcankoylan/Agent-Skills-for-Context-Engineering/blob/0129d834c3f03effb7567ab54560ab67c5aa4048/skills/compaction-control-profiling/SKILL.md#L2-L8) | 原件、读取范围和遗漏项分别对账 |
| [N07 MiniMax long-session-check](https://github.com/MiniMax-AI/mcode-stack/blob/0db1b4fb3b6270e173080d87b72c28516b299ddd/stacks/ronny/skills/long-session-check/SKILL.md#L3-L9) | 检查点跨轮还原与过期失效测试 |
| [N08 semantic-compactor rehydrate](https://github.com/clyde-tressler/semantic-compactor/blob/4ae72663fd2d19c179b348d856ff577b37692ec3/rehydrate/SKILL.md#L8-L14) | restore 从字段和原始摘要恢复 |
| [N09 LegalSeg](https://github.com/ShubhamKumarNigam/LegalSeg/blob/af1b45c52cab22a71ddea0bf13c987741b16f042/README.md#L1-L2) | 结构分段和发言人角色约束 |
| [N10 IBM Granite query_clarification](https://huggingface.co/ibm-granite/granitelib-rag-r1.0/blob/main/query_clarification/README.md) | answer_audit 六项核查，仅核记录内容 |
| [N11 Pythen](https://github.com/nguyenthanhasia/pythen/blob/45c0891ff23b7341cfd42b31a1c0b15d434348ac/README.md#L14-L20) | 显式前提、例外和撤回重算 |
| [N12 Carneades 3](https://github.com/carneades/carneades-3/blob/5d37c956f18ad0c72b8d2838234ddd001f88adf6/doc/manual/argument_graphs.md#L59-L65) | 支持、反向、冲突和最小来源组 |
| [N13 Lean CN Law](https://github.com/lean-cn-law/lean-cn-law/blob/c1f95ab18e9775a6a189ddd62268ea2aa8125e98/CnLaw/Semantics/CivilCommercial/JudicialInterpretations/TemporalEffect.lean#L1-L6) | 区分行为、受理、终审与制作时间 |
| [N14 Nomos](https://github.com/sboghossian/nomos/blob/209d4f023cbe406a8e54d787d7046ded61b25b02/README.md#L1-L6) | 法域、规则和例外独立检查 |
| [N15 RAGChecker](https://github.com/amazon-science/RAGChecker/blob/6091f08c00e676e87a970f2aeb4a23a484746348/README.md#L16-L22) | 在无关材料干扰下分开核对召回和反向内容 |
| [N16 ContractNLI](https://github.com/stanfordnlp/contract-nli/blob/eced6528dd3c1d14d73f9a87df8f7bdbc03126f9/index.md#L1-L7) | 原文支持、反向、缺失和冲突分别保留 |
| [N17 agent-loop-guard](https://github.com/nextbridgehq/agent-loop-guard/blob/354d233e85fd3f0a079af8857c7255e782b54ca6/README.md#L460-L466) | 规范化同一条号查询并合并重复请求 |
| [N18 Pathlayer](https://github.com/PathlayerLabs/pathlayer/blob/8706b3b536c1ced10b7fdc27a6e7f9ad8436870e/README.md#L22-L28) | 状态码、错误页、空响应和原文凭据分开 |
| [N19 programmatic-tool-calling](https://github.com/mhingston/agent-skills/blob/8c53f17de92d37799b390ab4eafe1f713abf4d5c/programmatic-tool-calling/SKILL.md#L25-L31) | 分配共享查询限额，缓存同一查询，零限额停查 |
| [N20 Spillway](https://github.com/saintmachines/spillway/blob/e9463c730a836ce3edc921472ddf3bac7b03558d/README.md#L50-L56) | 仅使用登记的法源和显式请求，原文内容不授予执行权 |
| [N21 llm-evaluation](https://github.com/SkillMedev/skills/blob/97a13607d669157a4a16d5ba79b77f208319f7b9/skills/llm-evaluation/SKILL.md#L26-L32) | 冻结合成正反例与失败回读 |
| [N22 eval-llm-judge](https://github.com/Calibre-Labs/reforge-ai-evals/blob/ad2640ee2a7ec0b6c3da4285dbbee7850d6735fa/skills/eval-llm-judge/SKILL.md#L27-L33) | 独立检查各字段及未知状态，不生成总分 |
| [N23 LAiW](https://github.com/Dai-shen/LAiW/blob/9895c7e454e15eae5a71dfe526ae33bf3a55d029/README.md#L106-L112) | 材料来源、行为时点、要件及引注分项审计 |

### 复验

```sh
python scripts/privacy_check.py
python scripts/release_sync_gate.py --root . --entry-check
JWZ_OFFICIAL_FETCH_MODE=OFFLINE_EXPLICIT PYTHONDONTWRITEBYTECODE=1 python -m unittest discover -s tests -p 'test_*.py' -q
```

The optional offline review packet runs the same public engine, then produces a source-linked HTML timeline and JSON records. A user-selected pair of linked revisions can also produce a detached plain-text Word comparison. No external weight files, third-party model calls or substantive legal judgments are included. Task changes are local to the same action, subject, source epoch and unit.
