# 同一行为，各方当时能知道什么

## 先看一个例子

一方先催办授权，两天后要求暂缓提交，第三天才登记收到授权。另一方内部更早就备好了文件。暂缓是等授权、节省经办成本，还是争取准备时间？

[合成样例](examples/synthetic-perspective.json)列了三种可检验的解释。催办回执与“完全没有推进授权”冲突。“等待授权”与“同时争取时间”仍可并存。另一方内部备妥不代表本人知道，次日登记也不能用于解释前一天的选择。调取原始授权通知、阅读回执和备料日志，才能进一步区分。撤回催办回执及其同源副本，针对“完全没有推进授权”的反证也随之撤下。撤回后仍不能认定该人未催办。

```sh
python -m pip install -r requirements.txt
JWZ_OFFICIAL_FETCH_MODE=OFFLINE_EXPLICIT python scripts/live_engine.py --input examples/synthetic-perspective.json --full --output comparison.json
python scripts/review_packet.py --input examples/synthetic-perspective.json --output review.zip
```

审阅包里的 review.html 可直接查看原始记录、排除理由、竞争解释和撤回影响。review.json 保留每条材料的位置。原件与审阅包沿用案件权限。

## 两条入口都回到原主控

1. **已有阅卷资料**。同案同卷同批同件，已唯一定位实际选择与经办人的，自动复用原有目的分支。把此人事前职责、知悉记录、可选处理方式与事后结果分开。记录仅相关时填问号。分支已有的相反材料单独核对。未标成文时间的资料只列入按行为日重建的条件视图，同时要求补核成文日期。
2. **其他经过**。宿主模型先根据本人原始记录建立实际可接触的范围。只在对应事件的 `knowledge_record_refs` 列已指向的同案本人事前记录编号。原件与人物号、时间和陈述不一致的留待核对。其他人发送通知本身不证明对方知道，要找接收方的签收或阅读记录。利益流向用 `benefit_flow_id` 追查，只是查找线索。保留具名签约、授权、组织职责等核查项。
3. **提出解释**。宿主读取 `questions` 和 `visible_statements`，按具体处境补充 `actor_perspectives`。按 goal_comparison 的原问题，逐个假定目标并比较当时可选行动。先不看后果，保留能解释同一选择的不同目标。再对照实际选择，说明需要什么独立材料才能区分。不得要求使用者手填矩阵。每个目标以 `case_id`、`record_id`、案内 `actor_id` 唯一定位，至少提出两种可相互检验的解释。每种含 `id`、`statement`、`kind`、`predictions`。类型沿用 ACHIX 的 direct、inverse、hidden、deception、structural。缺少某类只提示尚未考虑的方向，禁止为凑齐类型虚构事实。
4. **区分解释**。每个预测按事前记录编号写明与解释相容（+）、冲突（-）或难区分（?）及具体理由。未提供的关系保持未知。以三方代码比较有明确分歧的记录，逐一列反证。关系和理由属于提出者的假设。不存在从文字自动读出真实动机、真实知情、法律故意或人品的功能。
5. **回放**。保留原始材料和行为不变，用相同入口对照运行。特别检查换人、换时间、换案、撤同源、补反证后，哪些任务消失、新增或被替换。新原件必须重新入库。模拟不改原件，不为用户选择路线。

通用叙述目前要求可核的完整原句、日期头、案内行为人编号及匹配章节，样例使用“证据材料”段。事件时间和成文时间分列，带时区的时刻统一换算至 UTC+8。缺少日期精度、同日顺序不明、成文晚于选择、重号无法唯一定位或正文存在其他待分辨表述时，保留缺口。正文未完整匹配时不要按词语猜测动机。需要更早的独立凭证时，应回到原件查找。

## 程序复核位置

从 `claimant_terminal_delivery` 进入下列结果。

| 路径 | 核对内容 |
| --- | --- |
| `xiantian_dynamic_conduction.dependency_weight_contract.proposition_review.actor_perspectives` | 逐行为核对原文、时间、本人可见记录、缺口、备选解释和反向记录。未唯一绑定的目标在 unbound_targets |
| 同级的 `origin_removal_effects[group].changed_perspectives` | 一次撤回整个同源组，同时重算引用它的动作、联合条件与解释 |
| `xiantian_dynamic_conduction.route_system_detection` | 按转换回查直接分支和共享材料分支，重开已展开项与尚未展开项分列。perspective_feedback 记录每次撤回影响的行为 |
| `downstream_branch_basis.skill_conduction.by_action` | 看 origin_removal_feedback 的任务增减和 perspective_after。各专科共用的任务不相加 |
| `downstream_branch_basis.skill_conduction.by_branch` | material_review_refs 只追查材料，保持原行为、责任和权利归属 |

## 上游与许可

- 直接使用 [Google DeepMind Concordia 的 Document 与 View](https://github.com/google-deepmind/concordia/blob/82d836e172374eaefbfc5d0e52baae0bd2134dca/concordia/document/document.py) 和[原版情境、可选行为、情境反应与目标选择问题](https://github.com/google-deepmind/concordia/blob/82d836e172374eaefbfc5d0e52baae0bd2134dca/concordia/components/agent/question_of_recent_memories.py)。保留 [Apache-2.0 许可](third_party/concordia-LICENSE.txt)。
- 直接使用 [ACHIX](https://github.com/vasquezbrandon205/achix/tree/f64d4d4a3081237fb8d5fe816554da68c6a12217/achix) 的 Hypothesis、EvidenceItem、ACHMatrix、contradictions、generation_checklist 及 information_value_index。只判断记录能否区分假设，不输出动机排名或概率。OBSERVED 仅指确实看到了核对过的文字。保留 [Apache-2.0 许可](third_party/achix-LICENSE.txt)。
- [原始文件和校验清单](third_party/perspective_sources.json)记录固定提交和摘录范围。项目自有代码继续适用 MIT。没有下载模型权重、引入新服务或向第三方发送案卷。

## English

The existing controller uses Concordia document views to limit the information available at the time of each act. ACHIX checks competing explanations against source-linked observations. A disagreement identifies a record worth checking. It cannot establish knowledge, motive, responsibility or the preferred strategy. Dossier choices reuse the existing scoped alternatives. Other cases can supply competing explanations through the host model. An origin withdrawal replays the affected reviews and reports changes per actor and specialist. The local engine does not call an external model.
