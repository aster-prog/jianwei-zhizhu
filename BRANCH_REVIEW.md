# 逐分支复算与模拟回执

一份申请要求核对送达时间和签收人。答复只提到时间，签收人一项就应继续待核。下列操作使用仓库中的合成样例，在本地完成。

## 复算

```sh
python scripts/live_engine.py --input examples/synthetic-receipt.json --full --review-branches --output review.json
```

顶层 `branch_review` 用原始行为账、来源摘要和分支编号核对本轮结果。每条分支只计一次。同一分支同时发生两类变化时，主状态记条件变化，材料变化仍可在 `material` 查阅。计算中发现来源、分支或转移记录不一致时停止。材料未通过入口核验或没有原行为时返回 `NO_VERIFIED_TASKS`。

| 分支状态 | 样例条数 | 如何读 |
| --- | ---: | --- |
| CONDITIONAL_CHANGE | 83 | 至少一次假设转移改变了复核条件，可查 `changes` |
| MATERIAL_ONLY | 278 | 仅材料核对选项发生变化，未据此推定责任 |
| BOUND_NO_CHANGE | 2 | 已绑定来源，本次展开范围内未见变化 |
| UNKNOWN | 43 | 保留缺口、原因和所需材料 |

示例共 406 条分支。248 条能定位到具体核查任务，涉及 674 个核查项。分支总数、可定位任务数和核查项数分开统计。未展开部分见 `unexpanded`。以上数字只描述本例。

## 演练部分答复

以下代码从刚生成的结果取一项多问题请求，只回答第一问。用 UTF-8 原始字节计算每份记录的 SHA-256，按实际可得时间依次放入数组。

```python
import hashlib
import json
from pathlib import Path

review = json.loads(Path("review.json").read_text(encoding="utf-8"))["branch_review"]
proof = next(b["proof_request"] for b in review["branches"]
             if len(b.get("proof_request", {}).get("items", [])) > 1)
keys = [row["item"] for row in proof["items"]]
request = dict(schema="R35_SYNTHETIC_PROOF_RECEIPT", id="req", request="req",
               root="origin-a", page="1", task=proof["binding"],
               exposed="2025-03-01T12:00:00+08:00", requested=keys, addressed=[], declined=[])
reply = dict(request, id="reply", root="origin-b", exposed="2025-03-02T09:00:00+08:00",
             requested=[], addressed=keys[:1])
packets = []
for event in (request, reply):
    raw = json.dumps(event, ensure_ascii=False)
    packets.append(dict(raw=raw, sha256=hashlib.sha256(raw.encode("utf-8")).hexdigest()))
Path("packets.json").write_text(json.dumps(packets, ensure_ascii=False), encoding="utf-8")
```

```sh
python scripts/live_engine.py --input examples/synthetic-receipt.json --full --proof-receipts packets.json --output answered.json
```

`branch_review.proof_request_changes` 应显示一条分支收到答复。原分支的 `proof_request.items` 中，第一问标为 `COMPARE`，其余问题保留 `PENDING`。未见请求为 `UNKNOWN`，明确拒绝为 `DECLINED`，答复相互矛盾为 `CONFLICT`。同源副本保留记录，按来源去重。请求和答复使用不同来源编号。各事件编号全局唯一，时间必须含时区。只有日期的行为按东八区日界校验，同日先后仍须核实。

文件内的来源编号、页码和摘要只供核对，不能证明原件真实性或来源独立性。模拟回执不写入原始行为账，不触发对外操作，也不代替使用者选择。变更材料后重新生成任务绑定。输出可能含原始材料，应按原材料的权限保管。

## 维护时只读检查适配器

`python scripts/checkpoint_review.py --root BATCH_DIRECTORY --tip tip.json`

仅在维护者已有独立核定的批次索引时使用。入口文件指定 `batch`、`run`、`done`、`privacy` 四个 SHA-256。按各批次记录中的父项逐次回查，逐段核对断点摘要、384 个张量的布局、可打印字节与原扫描回执。缺项、命中、隔离标记或摘要冲突返回 `HOLD`，退出码 2。命中仅是模式匹配，需独立查明含义。

`CHECKED` 只覆盖指定链中的适配器布局、可打印字节和回执。不核验训练语料、优化器或真实案件效果，不证明模型无记忆风险。工具始终返回 `training_authorized=false`。安装和使用插件不需要模型、显卡、云账号或训练费用。

## English

Run the first command to replay the validated branches. The example has 406 distinct branches. It separates conditional changes from material checks and keeps unresolved branches visible. The second command uses a local, synthetic request and reply. Only the first item receives a response. The other requested items remain pending. No reply enters the evidence ledger or chooses a legal outcome.

The optional maintenance command checks the specified chain of adapter receipts and printable byte patterns offline. A positive match calls for review. A clean check neither certifies privacy nor grants permission to train. The plugin ships without weights, training data or cloud launchers.
