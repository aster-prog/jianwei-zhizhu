"""Local simulation of item-level replies. No evidence or legal effects are inferred."""
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
import re

LOCAL = timezone(timedelta(hours=8))
FORMAT = "R35_SYNTHETIC_PROOF_RECEIPT"


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _unique(pairs):
    result = dict(pairs)
    _require(len(result) == len(pairs), "duplicate JSON field")
    return result


def _action_time(value):
    stamp = datetime.fromisoformat(value)
    return stamp if stamp.tzinfo else stamp.replace(tzinfo=LOCAL)


QUESTIONS = {
    "ACTOR_DOMAIN_PURPOSE_HYPOTHESIS": "核对原行为及目的假设的反证",
    "ACTOR_INTENT_INQUIRY": "分辨行为前已知信息与事后获悉材料",
    "ALL_CRIMINAL_OFFENSE_ELEMENTS": "逐项比对客观要件、主观要件及合法解释",
    "DYNAMIC_NORM_REQUEST": "核对行为时法源及过渡条款",
    "DYNAMIC_RIGHT_OPPORTUNITY": "核对权利主体及行使前提",
    "EXACT_THREE_DOMAIN_PATH": "按原责任轨道核对构成要件",
    "HISTORICAL_ACTOR_CHOICE_RECORD": "区分曾有选择与实际选择",
    "LAW_ROUTE_ALL_COVERAGE": "核对候选路径的事实前提与排除条件",
    "PROCEDURAL_GENESIS_AND_FEES": "核对程序启动依据与费用凭证",
    "PROVIDER_ACTION_OWNER_TARGET_DOCUMENT_DEADLINE_STATUS": "核对承办主体、文书、起算点与回执",
    "PROVIDER_ACTOR_PROCEDURE_CHOICE_MATRIX": "逐方对照当时可选及实际采取的程序动作",
    "PROVIDER_ADDITIONAL_CLAIMANT_PROGRAMS": "核对补充申请的独立受理条件",
    "PROVIDER_ALL_PROCEDURAL_EVIDENCE_PORTS": "核对证据保管主体与法定调取路径",
    "PROVIDER_CONNECTED_CONTEXTUAL_PROOF_AND_LAW_REVIEW": "按有向关系核对两端事实及各自行为时法",
    "PROVIDER_CONNECTED_HUMAN_CHOICE_ATTACK_PLANS": "核对前后行为及替代原因",
    "PROVIDER_CONTINUOUS_BEHAVIOR_COOPERATION_AND_PROCEDURE_REVIEW": "核对行为连续性与独立履职解释",
    "PROVIDER_CONTINUOUS_BEHAVIOR_RESPONSIBILITY_CHANNEL_TASKS": "逐卷核对管辖分工与移送条件",
    "PROVIDER_EVIDENCE_BURDEN_PROOF_ACTIONS": "按待证事实分别核对举证主体与举证范围",
    "PROVIDER_HUMAN_INITIATED_ACTION_DEMANDS": "核对行为人及实施权限",
    "PROVIDER_LAW_SOURCE_TREE_ACTIONABLE_REQUESTS": "核对上位依据与适用版本",
    "PROVIDER_NORM_TO_CLAIMANT_ACTIONS": "核对义务条款与可申请事项",
    "PROVIDER_OFFICIAL_SOURCE_LEGAL_RESEARCH_REQUESTS": "核对官方原件、条号、施行与失效日期",
    "PROVIDER_PERSON_DUTY_TO_SPECIFIC_RESPONSIBILITY_REQUESTS": "核对任期、法定职责与具体行为",
    "PROVIDER_PREISSUE_LITIGATION_ATTACK": "逐项核对起诉前行为与后续时间顺序",
    "PROVIDER_REVERSE_LIABILITY_TO_PROOF_TASKS": "从具体责任要件回查证明任务及反证",
    "PROVIDER_RIGHTS_GENERATED_CLAIMANT_ACTIONS": "核对权利来源与请求主体资格",
    "PROVIDER_RIGHTS_GENERATED_CLAIMANT_REQUESTS": "核对请求对象、程序及期限",
    "ROLE_SANCTION_CONDITION": "核对职权来源、责任条件及免责事由",
    "SIX_CONDITIONAL_PROGRAMS": "核对程序入口、申请条件及备选路径",
    "ZERO_SOURCE_CLAIM_OPPORTUNITIES": "回溯请求基础与原始行为",
}


def fingerprint(value):
    return sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def links(report, operands, questions=QUESTIONS):
    for row in report["branches"]:
        proof = row["exact_task"]
        if not proof or row["family"] not in questions:
            continue
        actions = []
        for link in row["material"]:
            item = operands[link["action_id"]]
            if (len(item["actor_ids"]) != 1 or not item["occurred_at"] or not item["source_root"]
                    or not item["case_id"] or not item["source_record_digest"]):
                break
            try:
                _action_time(item["occurred_at"])
            except (ValueError, TypeError):
                break
            actions.append(dict(
                action=link["action_id"], case=item["case_id"], actor=item["actor_ids"][0], when=item["occurred_at"],
                source_root=item["source_root"], source_sha256=item["source_record_digest"], trace=link["trace_id"],
            ))
        if not actions or len(actions) != len(row["material"]):
            continue
        task = dict(
            source_lock_sha256=fingerprint(report["source_lock"]), epoch=report["source_lock"]["corpus_sha256"],
            branch=row["id"], family=row["family"], target=row["source"], proof=proof,
            actions=actions, question=questions[row["family"]],
        )
        yield fingerprint(task), task


def parse_packets(data):
    rows = json.loads(data.decode("utf-8"), object_pairs_hook=_unique)
    _require(type(rows) is list and rows, "empty receipts")
    packets = []
    for row in rows:
        _require(type(row) is dict and set(row) == {"raw", "sha256"} and type(row["raw"]) is str,
                 "invalid receipt envelope")
        packets.append((row["raw"].encode("utf-8"), row["sha256"]))
    return packets


def record(raw, expected):
    _require(type(raw) is bytes and sha256(raw).hexdigest() == expected, "receipt digest mismatch")
    event = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)
    fields = {"id", "page", "root", "request", "exposed", "task"}
    _require(type(event) is dict and set(event) == fields | {"schema", "requested", "addressed", "declined"}
             and event["schema"] == FORMAT, "invalid receipt")
    for key in fields:
        val = event[key]
        _require(type(val) is str and 0 < len(val) <= 256 and val == val.strip() and val.isprintable(),
                 "invalid receipt field")
    _require(re.fullmatch(r"[0-9a-f]{64}", event["task"]), "invalid task")
    for key in ("requested", "addressed", "declined"):
        _require(type(event[key]) is list and all(type(k) is str for k in event[key]), "invalid item list")
    return event


def items(task):
    units = task["proof"]["tasks"]
    return {fingerprint([i, text]): text for i, text in enumerate(units["record_checks_in_operand_order"])} | {
        fingerprint(["independent", text]): text for text in units["independent_checks"]}


ACTIONS = {
    "UNKNOWN": "补核受理范围与请求原件",
    "PENDING": "核对办理进度及起算依据",
    "CONFLICT": "保全相互矛盾的答复，核对变更依据与时序",
    "DECLINED": "核对不予办理的理由与适用的复核途径",
    "COMPARE": "核对答复是否逐项回应，并保留质证与补正路径",
}


def delivery(task, events):
    binding = fingerprint(task)
    needed = items(task)
    _require(needed and task["actions"], "missing proof task")
    last = max(_action_time(a["when"]) for a in task["actions"])
    request = None
    history = []
    signs = defaultdict(set)
    for event, digest in events:
        now = datetime.fromisoformat(event["exposed"])
        _require(now.tzinfo and now >= last and event["task"] == binding, "cross-task or earlier receipt")
        last = now
        pos, neg = event["addressed"], event["declined"]
        if request is None:
            _require(event["requested"] == sorted(needed) and event["request"] == event["id"]
                     and not pos and not neg, "missing or incomplete request")
            request = event
        else:
            _require(event["request"] == request["id"] and not event["requested"], "incorrect request")
            _require(event["root"] != request["root"], "self-confirmation")
            _require(pos + neg and len(set(pos + neg)) == len(pos + neg)
                     and set(pos + neg) <= needed.keys(), "ambiguous reply")
            for entries, sign in ((pos, 1), (neg, -1)):
                for item in entries:
                    signs[item].add((event["root"], sign))
        history.append(dict(event, sha256=digest))
    rows = []
    for item, check in sorted(needed.items()):
        observed = {sign for root, sign in signs[item]}
        if not request:
            state = "UNKNOWN"
        elif observed == {1, -1}:
            state = "CONFLICT"
        elif observed == {-1}:
            state = "DECLINED"
        elif observed == {1}:
            state = "COMPARE"
        else:
            state = "PENDING"
        rows.append(dict(item=item, check=check, state=state, action=ACTIONS[state],
                         response_roots=sorted({root for root, sign in signs[item]})))
    return dict(binding=binding, task=task, items=rows, history=history, legal_effect=None, decision=None)


def attach(report, operands, packets):
    indexed = defaultdict(list)
    seen = set()
    if packets is not None:
        _require(type(packets) in (list, tuple) and packets, "empty receipts")
        for raw, expected in packets:
            event = record(raw, expected)
            _require(event["id"] not in seen, "duplicate event")
            seen.add(event["id"])
            indexed[event["task"]].append((event, expected))
    tasks = dict(links(report, operands))
    _require(indexed.keys() <= tasks.keys(), "receipt without exact task")
    rows = {branch["id"]: branch for branch in report["branches"]}
    states = Counter()
    changed = Counter()
    for pin, task in tasks.items():
        result = delivery(task, indexed[pin])
        rows[task["branch"]]["proof_request"] = result
        states.update(r["state"] for r in result["items"])
        if any(r["state"] in {"COMPARE", "DECLINED", "CONFLICT"} for r in result["items"]):
            changed[task["family"]] += 1
    report["proof_request_changes"] = dict(
        eligible=len(tasks), branches=sum(changed.values()), families=dict(changed),
        items=dict(states), events=len(seen), scope="SYNTHETIC_REQUEST_DISPOSITION_ONLY", legal_conclusions=None)
