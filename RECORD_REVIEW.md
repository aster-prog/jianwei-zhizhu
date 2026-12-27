# 如何复查一条送达记载 / Reviewing a service record

在仓库根目录装好依赖后运行。样例全为虚构，离线执行。

~~~sh
python3 -m pip install -r requirements.txt
python3 scripts/live_engine.py --input examples/synthetic-receipt.json --full --output result.json
python3 -m unittest discover -s tests -p 'test_record_review.py' -v
~~~

样例里有三件事。原告提交申请要求核对回执，文书记载原告收到了特定庭次的传票，法院另有记载未到庭的裁定。只删收件凭据，前后两条仍须保留。证据文字和程序效力分开核。

| 只改回证 | 对“原告收到该传票”的记录判断 | 下一步 |
| --- | --- | --- |
| 原句与事件吻合 | 仅有支持 | 核签收主体、原件和相反记录 |
| 改成“未收到” | 仅有反向记载 | 核否认出处与正面凭证 |
| 改成另一个人、移到相对方引语、删除回证，分别测试 | 未知 | 保留有出处的线索，找同案同人同庭次原件 |
| 增加另案同名人的否认 | 原判断不变 | 不跨案借用 |
| 增加同案、同人、同一文书的否认 | 冲突 | 分开核两份原始记录 |
| 复制回证并改文件标识 | 原判断不变 | 同源只产生一组条件 |

## 可复算范围

- 事件文字采用完整句式，如“原告收到编号为T-1的2025年1月4日开庭传票”。正文的同一句须有日期和本案人员标识，例如“证据材料：2025-01-03 party_a 原告收到编号为T-1的2025年1月4日开庭传票。”程序可以识别限定范围内的角色、文书、动词和否定。未知句式不作强行匹配。算法尚不能覆盖自由叙事、无编号文书或代理签收的法律效果。
- 原声明、所用原文、同源组、任务差量以及显式例外可按[主控说明](skills/case-issue-engine/xiantian.md)反查。每个任务按是否出现计一次。撤去唯一支持来源后，核对支持原件换成获取匹配原件，总数差为零，但选项发生了替换。实际证据强弱、责任和胜率无数值。只模拟单个来源组与每种记载方向的整组撤回，不穷举全部组合。
- 引文只从已读材料定位，按规范全名与原行为日期回查。版本区间左闭右开。重叠窗口并列，未来版本保留作对照。仅对匹配的实际请求回执校验指纹。条文存在不代表其适用或支持主张。
- Word 主文按接受和拒绝两种修订视图分别读取，列明部件摘要、作者和修订时间。复杂排版、批注、页眉页脚、隐藏内容与真实作者仍待核，不自动接纳修订，不把视图计入已验证事实。

## 接入与许可 / Sources and licenses

| 实际运行位置 | 复用内容和限制 |
| --- | --- |
| [条文指纹](scripts/clause_index_audit.py) | 原样引入 [Elysia4 的 audit_state.py](https://github.com/Elysia4/chinese-law-vector-codex-skill/blob/f6804396996cdbd438bfa505346b86d05345f4fc/scripts/audit_state.py)。[MIT 许可](third_party/Elysia4-LICENSE.txt)。逐版本对比文本的精确摘要，未包含第三方法规库。 |
| [Word 修订](scripts/docx_views.py) | 复用 Big Stephen 的 [docx-trackdiff](https://github.com/stephenlzc/docx-trackdiff/blob/1b873b586b1c12b6e831f4bac8c121be102a39ab/scripts/verify_tracked.py) 中的命名空间、qn 和 view_paras。[MIT 许可](third_party/docx-trackdiff-LICENSE.txt)。本地限量解包，不调用其文件写入功能。 |
| [命题比较](scripts/xiantian_proposition_review.py) | [RapidFuzz](https://github.com/rapidfuzz/RapidFuzz) MIT，使用字符编辑位置帮助复核。近似度不会决定证据归属。 |
| [法源定位](scripts/source_citation_review.py) | [intervaltree](https://github.com/chaimleib/intervaltree) Apache-2.0，按行为日期查版本，缺少生效时点的版本保留待核。 |

专业方法采用本地确定性实现。[Granite RAG](https://huggingface.co/ibm-granite/granitelib-rag-r1.0) 的分项核验用于拆分澄清、可回答性和来源问题。[RAGChecker](https://github.com/amazon-science/RAGChecker/tree/6091f08c00e676e87a970f2aeb4a23a484746348) 和 [ContractNLI](https://github.com/stanfordnlp/contract-nli/tree/eced6528dd3c1d14d73f9a87df8f7bdbc03126f9) 的逐命题核对思路用于区分支持、反向、未提及和额外的冲突态。参照 [Pythen](https://github.com/nguyenthanhasia/pythen/tree/45c0891ff23b7341cfd42b31a1c0b15d434348ac) 的反事实思路模拟撤回，对缺件与未知例外保留空值。未加载这些项目的模型、提示词集、训练数据或评测集。

The public entry replays scoped documentary statements, grouped source withdrawals, declared conditions and statutory version windows. Review counts measure changes to tasks only. Matching text cannot determine service validity. The synthetic controls test software behavior and do not measure model accuracy or legal outcomes.
