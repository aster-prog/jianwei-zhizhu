"""Source-anchored composition for the incumbent Xiantian conductor.

No scheduler or second ledger: the original adapters remain the calculators.
Only uniquely matched, source-anchored scopes with a matching task subject
can share one state vector. All transitions remain hypothetical task windows.
"""
from __future__ import annotations

from collections import defaultdict
from copy import deepcopy
from hashlib import sha256
import json
import re
from dossier_archive_review import RULES

SCOPE_KEYS = ("case_id", "volume_id", "batch_id", "item_code", "document_id")
CROSS_WINDOW = "CROSS::TASK_WINDOW"
CROSS_RESTART = "CROSS::RESTART_AFTER_RESPONSE"
CROSS_MATERIAL_PROVIDER = "CROSS::MATERIAL_REPORT"
CROSS_MATERIAL_ACCEPTED = "CROSS::MATERIAL_REPORT_ACCEPTED"
CROSS_MATERIAL_APPLIED = "CROSS::MATERIAL_REPORT_CONSIDERED"


def _digest(v):
    return sha256(json.dumps(v, sort_keys=True, ensure_ascii=False,
                             separators=(",", ":"), default=str).encode()).hexdigest()


def _prefix(tag, key):
    return tag + "::" + key


def _ordered(values):
    return list(dict.fromkeys(values))


def _valid_anchor(a, corpus):
    if not isinstance(a, dict):
        return False
    d = corpus.get(a.get("doc_id"))
    if not d or a.get("source_root") != d.get("source_root"):
        return False
    p, q, exact = a.get("start"), a.get("end"), a.get("exact")
    if type(p) is not int or type(q) is not int or not isinstance(exact, str) or not exact.strip():
        return False
    field = next((f for f in d.get("machine_fields", []) if f.get("field") == "body"), None)
    if not field:
        alias = (d.get("text_field_aliases") or {}).get("body")
        field = next((f for f in d.get("machine_fields", []) if f.get("field_id") == alias), None)
    if not field:
        return False
    body = field.get("exact_supplied_text") or ""
    span_sha = sha256(exact.encode("utf-8")).hexdigest()
    return (0 <= p < q <= len(body) and body[p:q] == exact and
            a.get("text_sha256") in (span_sha,field.get("content_sha256")) and
            a.get("field_sha256",field.get("content_sha256")) == field.get("content_sha256"))


def _token(text, token):
    token = str(token or "")
    if not token:
        return False
    return (bool(re.search(r"(?<![A-Za-z0-9_-])"+re.escape(token)+r"(?![A-Za-z0-9_-])",text))
            if token.isascii() else token in text)


def _candidate(life, link, dossiers, corpus):
    if not isinstance(link, dict) or link.get("kind") != "LIFECYCLE_DOSSIER":
        return None, "UNSUPPORTED_OR_UNDECLARED_CONNECTION_KIND", []
    scope = {k: link.get(k) for k in SCOPE_KEYS}
    if not all(isinstance(v, str) and v.strip() for v in scope.values()):
        return None, "INCOMPLETE_EXACT_SCOPE", []
    if scope["case_id"] != (life.get("scope") or {}).get("case_id"):
        return None, "REPORT_CASE_SCOPE_CONFLICT", []
    docs = link.get("source_doc_ids")
    anchors = link.get("source_anchor_refs")
    if (not isinstance(docs, list) or not docs or not isinstance(anchors, list) or not anchors or
        not set(docs) <= set(life.get("evidence_refs") or []) or not set(docs) <= set(corpus) or
        any(not _valid_anchor(a, corpus) or a["doc_id"] not in docs for a in anchors) or
        set(docs) != {a["doc_id"] for a in anchors}):
        return None, "CONNECTION_SOURCE_OR_EXACT_ANCHOR_UNVERIFIED", []
    # A link is not inferred from same-case coexistence. Its own report must
    # locate the specific volume, batch, item and document in the original text.
    joined = "\n".join(a["exact"] for a in anchors)
    item_label = link.get("item_code_source_label") or scope["item_code"]
    actual_labels = [scope["item_code"]] + list((RULES.get(scope["item_code"]) or {}).get("material_aliases",[]))
    if (any(not _token(joined,scope[k]) for k in ("volume_id","batch_id","document_id")) or
        item_label not in actual_labels or not _token(joined,item_label) or
        any(corpus[a["doc_id"]].get("case_id") != scope["case_id"] for a in anchors)):
        return None, "REPORT_DOES_NOT_ANCHOR_COMPLETE_DOSSIER_SCOPE", []
    actor = link.get("actor_ref")
    if actor is not None and (not link.get("actor_labels_in_original") or
                             any(not _token(joined,n) for n in link["actor_labels_in_original"])):
        return None, "REPORT_ACTOR_LABEL_NOT_SOURCE_ANCHORED", []
    windows = [w for w in life.get("task_windows", []) if w.get("actor_ref") == actor
               and w.get("dimension") in life.get("affected_task_dimensions",[])
               and (not link.get("task_dimension") or
                    w.get("dimension") == link["task_dimension"])]
    if len(windows) != 1:
        return None, "REPORT_TASK_SUBJECT_OR_WINDOW_AMBIGUOUS", []
    window = windows[0]
    if window.get("dimension") not in {d["id"] for d in life.get("dimensions", [])}:
        return None, "REPORT_TASK_WINDOW_NOT_DECLARED", []
    matches = [d for d in dossiers if all((d.get("scope") or {}).get(k) == v for k, v in scope.items())]
    # Where multiple exact-scope handler models exist, do not choose by ordering
    # or a merely coincident role. Preserve every candidate and reject ambiguity.
    same = [d for d in matches if (d.get("actors") or {}).get("REQUESTER") == actor]
    if not matches:
        return None, "NO_EXACT_DOSSIER_SCOPE", []
    if not same:
        return None, "REQUESTER_IDENTITY_MISMATCH_OR_UNBOUND", [d["model_id"] for d in matches]
    if len(same) != 1:
        return None, "MULTIPLE_EXACT_DOSSIER_SCOPE_SUBJECT_MATCHES", [d["model_id"] for d in same]
    dossier = same[0]
    if actor is None:
        # Both sides must remain unassigned and the report must independently
        # anchor this affected procedural role; do not borrow either party ID.
        if link.get("role_explicitly_anchored") is not True:
            return None, "UNATTRIBUTED_ROLE_NOT_SOURCE_ANCHORED", [dossier["model_id"]]
    return (dossier, window), "EXACT_SCOPE_AND_TASK_SUBJECT_MATCH", [dossier["model_id"]]


def _material_reports(result, life, dossier, window, corpus):
    """Independent later material-delivery report, never a proved receipt.

    The handler and recipient must be independently bound to the same
    existing scope; the new report itself must locate every scope token.
    """
    from xiantian_lifecycle import _anchored_report, _day
    scope = dossier["scope"]
    case_id = scope["case_id"]
    report_day = _day((life.get("scope") or {}).get("report_date"))
    handler = (dossier.get("actors") or {}).get("HANDLER")
    recipient = window.get("actor_ref")
    if not report_day or not handler or not recipient or handler == recipient:
        return []
    p_root=result.get("all_participant_actor_root") or {}
    people={x["actor_id"]:x for x in p_root.get("participants",[])}
    root_actions={x["action_id"]:x for x in p_root.get("actions",[])}
    def labels(who):
        return sorted({str(r["local_actor_id"]) for r in people.get(who,{}).get("case_roles",[])
                       if r.get("case_id")==case_id and r.get("local_actor_id")})
    handler_labels, recipient_labels=labels(handler),labels(recipient)
    if not handler_labels or not recipient_labels:
        return []
    aliases=[scope["item_code"]]+list((RULES.get(scope["item_code"]) or {}).get("material_aliases",[]))
    grouped={}
    for action in (result.get("origin_master_action_ledger") or {}).get("actions",[]):
        aid=action["action_id"]
        day=_day(action.get("occurred_at"))
        description=action.get("original_human_context")
        if (action.get("case_id") != case_id or not day or day <= report_day or
            not isinstance(description,str) or root_actions.get(aid,{}).get("primary_actor_id")!=handler or
            handler not in action.get("actor_ids",[])):
            continue
        if ("已补交本项材料" not in description or
            re.search(r"未补交|没有补交|并非|否认|据称|转述|涉嫌|如果|假设|可能|尚未|未曾|他人称", description)):
            continue
        if not all(_token(description,scope[k]) for k in ("volume_id","batch_id","document_id")):
            continue
        matched_label=next((x for x in aliases if _token(description,x)),None)
        if not matched_label or not any(_token(description,l) for l in handler_labels):
            continue
        # The actual addressed recipient, rather than any same-case actor or
        # a merely coincident string elsewhere in the report, must be explicit.
        recipients=[l for l in recipient_labels if re.search(r"(?:给|向|交予|交给)\s*"+re.escape(l)+
                    (r"(?![A-Za-z0-9_-])" if l.isascii() else ""),description)]
        if not recipients:
            continue
        for did in action.get("evidence_refs",[]):
            source=corpus.get(did)
            if not source:
                continue
            ref=_anchored_report(source,description,case_id,day)
            if not ref:
                continue
            anchor={**ref,"exact":ref["exact_hit"],"text_sha256":ref["sha256"]}
            if not _valid_anchor(anchor,corpus):
                continue
            key=(source["source_root"],day,description)
            row=grouped.setdefault(key,{"report_id":"MATERIAL-REPORT-"+_digest([scope,key,handler,recipient])[:24],
                "case_scope":deepcopy(scope),"source_root":source["source_root"],"event_date":day,
                "prior_lifecycle_report_date":report_day,"handler_actor_id":handler,
                "recipient_actor_id":recipient,"recipient_labels_in_original":recipients,
                "material_label_in_original":matched_label,"source_doc_ids":[],
                "source_anchor_refs":[],"original_action_ids":[],"original_path_ids":[],
                "report_only_actual_receipt_not_independently_verified":True,
                "new_legal_effect_not_established":True})
            row["source_doc_ids"].append(did)
            row["source_anchor_refs"].append(anchor)
            row["original_action_ids"].append(aid)
            row["original_path_ids"].extend(p for ids in action.get("responsibility_exact_path_ids_by_domain",{}).values() for p in ids)
    for row in grouped.values():
        for key in ("source_doc_ids","original_action_ids","original_path_ids"):
            row[key]=sorted(set(row[key]))
        row["source_anchor_refs"]=list({_digest(a):a for a in row["source_anchor_refs"]}.values())
    return sorted(grouped.values(),key=lambda r:(r["event_date"],r["report_id"]))


def _composite(life, dossier, window, proofs, corpus, material_reports):
    parts = [deepcopy(life), deepcopy(dossier)]
    ids = [m["model_id"] for m in parts]
    dim, specs, actors, role_refs = [], {}, {}, {}
    for m in parts:
        tag = m["adapter"]
        for d in m["dimensions"]:
            dim.append({**deepcopy(d), "id": _prefix(tag, d["id"]),
                        "component_model_id": m["model_id"], "component_dimension_id": d["id"]})
        for n, spec in m["providers"].items():
            specs[_prefix(tag,n)] = {**deepcopy(spec),
                "reads": [_prefix(tag,x) for x in spec["reads"]],
                "depends_on": [_prefix(tag,x) for x in spec["depends_on"]]}
        for n, a in (m.get("actors") or {}).items():
            actors[_prefix(tag,n)] = a
        for n, refs in (m.get("actor_source_refs") or {}).items():
            role_refs[_prefix(tag,n)] = deepcopy(refs)
    actors["DOSSIER::BOTH_PARTIES"] = None
    for w in life.get("task_windows", []):
        actors[_prefix("LIFECYCLE",w["procedural_role"])] = w.get("actor_ref")

    # Window gating reads from the lifecycle component and precedes the dossier
    # requester computation. No artificial provider dependency cycle is added.
    # The real repeated-state graph can still contain voluntary restart cycles.
    task = _prefix("LIFECYCLE",window["dimension"])
    restart = _prefix("LIFECYCLE","RESTART_CONDITION")
    request = "DOSSIER::REQUEST_OPEN"
    material = "DOSSIER::MATERIAL_RESPONSE"
    reason = "DOSSIER::REASON_RESPONSE"
    closing = "DOSSIER::ROUND_CLOSED"
    if not {task,restart,request,material,reason,closing} <= {d["id"] for d in dim}:
        raise AssertionError("XIANTIAN_COMPOSITION_REQUIRED_TYPED_DIMENSION_MISSING")
    specs[CROSS_WINDOW] = {"reads":[task], "depends_on":["LIFECYCLE::LIFE_REPORT"]}
    specs["DOSSIER::REQUESTER"]["reads"] = _ordered(specs["DOSSIER::REQUESTER"]["reads"]+[task])
    specs["DOSSIER::REQUESTER"]["depends_on"] = _ordered(specs["DOSSIER::REQUESTER"]["depends_on"]+[CROSS_WINDOW])
    # Joint provider can only expose JOINT actions requiring the same paused
    # requester when that requester's task window is open; independent other
    # party review and handler replies are not suppressed.
    specs["DOSSIER::COUNTERPARTY_JOINT"]["reads"] = _ordered(specs["DOSSIER::COUNTERPARTY_JOINT"]["reads"]+[task])
    specs["DOSSIER::COUNTERPARTY_JOINT"]["depends_on"] = _ordered(specs["DOSSIER::COUNTERPARTY_JOINT"]["depends_on"]+[CROSS_WINDOW])
    specs[CROSS_RESTART] = {"reads":[task,restart,request,material,reason,closing],
                             "depends_on":["LIFECYCLE::REVIEW_CONTINUATION","DOSSIER::HANDLER"]}
    actors[CROSS_WINDOW] = window.get("actor_ref")
    actors[CROSS_RESTART] = window.get("actor_ref")
    report_kind=life.get("source_report_kind") or (life.get("scope") or {}).get("report_kind")
    if material_reports:
        report_refs=sorted({did for r in material_reports for did in r["source_doc_ids"]})
        report_actor=(dossier.get("actors") or {}).get("HANDLER")
        dim.extend([
            {"id":CROSS_MATERIAL_ACCEPTED,"label":"假设接受同一卷批材料补交报告","initial":[0,1],
             "actor_ref":report_actor,"source_refs":report_refs,"epistemic_state":"SOURCE_ANCHORED_REPORT_NOT_PROVED_RECEIPT"},
            {"id":CROSS_MATERIAL_APPLIED,"label":"本次到件报告已在演算中使用（防止重复事件）","initial":[0],
             "actor_ref":report_actor,"source_refs":report_refs,"epistemic_state":"HYPOTHETICAL_REPORT_APPLIED_NOT_ACTUAL_RECEIPT"}])
        specs[CROSS_MATERIAL_PROVIDER]={"reads":[CROSS_MATERIAL_ACCEPTED,CROSS_MATERIAL_APPLIED,request,material],
            "depends_on":["DOSSIER::HANDLER"]}
        actors[CROSS_MATERIAL_PROVIDER]=report_actor
        role_refs[CROSS_MATERIAL_PROVIDER]=report_refs
    role_refs[CROSS_WINDOW] = sorted({a["doc_id"] for p in proofs for a in p["source_anchor_refs"]})
    role_refs[CROSS_RESTART] = role_refs[CROSS_WINDOW]
    evidence = sorted(set().union(*(set(m.get("evidence_refs") or []) for m in parts),
                                  *(set(p["source_doc_ids"]) for p in proofs),
                                  *(set(r["source_doc_ids"]) for r in material_reports)))
    roots = sorted({corpus[d]["source_root"] for d in evidence})
    observations = {}
    for m in parts:
        for obs in m.get("source_observations", []):
            if all(k in obs for k in ("source_anchor","observation_id","event_date")) and obs["source_anchor"].get("doc_id") in evidence:
                observations[_digest(obs)] = deepcopy(obs)
    for r in material_reports:
        for anchor in r["source_anchor_refs"]:
            obs={"observation_id":r["report_id"]+":"+anchor["context_sha256"],
                 "kind":"LATER_SAME_SCOPE_MATERIAL_REPORT","event_date":r["event_date"],
                 "actor_id":r["handler_actor_id"],"source_anchor":deepcopy(anchor)}
            observations[_digest(obs)]=obs
    report_action_ids={a for r in material_reports for a in r["original_action_ids"]}
    report_path_ids={p for r in material_reports for p in r["original_path_ids"]}
    return {
        "model_id": "COMPOSITE-" + _digest([ids,window["dimension"],proofs,material_reports])[:24],
        "adapter":"COMPOSITE",
        "scope": {**deepcopy(dossier["scope"]), "connection_kind":"LIFECYCLE_DOSSIER",
                  "task_subject":window.get("actor_ref"),"task_dimension":task},
        "component_models": parts, "component_ids": ids,
        "component_scopes": [deepcopy(m["scope"]) for m in parts],
        "connection_source_proofs": deepcopy(proofs),
        "lifecycle_report_kind": report_kind,
        "later_same_scope_material_reports": deepcopy(material_reports),
        "connection_legal_effect_unproven": True,
        "dimensions":dim,"providers":specs,"actors":actors,"actor_source_refs":role_refs,
        "source_observations":list(observations.values()), "evidence_refs":evidence,"source_roots":roots,
        "original_action_ids":sorted(set().union(*(set(m.get("original_action_ids") or []) for m in parts),report_action_ids)),
        "original_path_ids":sorted(set().union(*(set(m.get("original_path_ids") or []) for m in parts),report_path_ids)),
        "requester_context_action_ids":sorted(set().union(*(set(m.get("requester_context_action_ids") or []) for m in parts))),
        "linked_task_window":task, "linked_restart_condition":restart,
        "linked_subject":window.get("actor_ref"),
        "history_sensitive_dimension_ids":_ordered(
            [_prefix(m["adapter"],d) for m in parts for d in m.get("history_sensitive_dimension_ids",[])]
            + [material,reason] + ([CROSS_MATERIAL_ACCEPTED,CROSS_MATERIAL_APPLIED] if material_reports else [])),
        "initial_stratify_dimension_ids":["LIFECYCLE::REPORT_ACCEPTED","LIFECYCLE::RESTART_CONDITION","DOSSIER::REQUEST_OPEN"]
            + ([CROSS_MATERIAL_ACCEPTED] if material_reports else []),
        "decision_owner":"USER","no_actual_external_actions":True,
        "no_legal_right_loss_or_new_legal_effect_inferred":True,
        "model_limit":"只模拟已锚定同一任务的暂停/重启和卷宗回复反馈，不等于撤诉、放弃质证、实际终结或新权利成立；真实材料及法律条件须重新入库、核证。"
    }


def compose(models, result):
    """Replace only uniquely source-bound lifecycle+dossier pairs.

    Resolve the complete candidate relation before replacing any model. A
    many-to-one/many-to-many proposal is disclosed and none of those ambiguous
    original models are consumed.
    """
    corpus = {d["doc_id"]:d for d in (result.get("machine_context_intake") or {}).get("sources", [])}
    lives=[m for m in models if m.get("adapter")=="LIFECYCLE"]
    dossiers=[m for m in models if m.get("adapter")=="DOSSIER"]
    audit, claims = [], defaultdict(list)
    for m in lives:
        for link in m.get("scope_link_candidates", []):
            pair, status, refs = _candidate(m,link,dossiers,corpus)
            entry={"lifecycle_model_id":m["model_id"],"candidate":deepcopy(link),
                "candidate_dossier_ids":refs,"status":status,"connected":False}
            audit.append(entry)
            if pair:
                d,w=pair
                key=(m["model_id"],d["model_id"],w["dimension"])
                claims[key].append((m,d,w,link,entry))
    uses=defaultdict(set)
    for key in claims:
        for mid in key[:2]:
            uses[mid].add(key)
    replaced, consumed = {}, set()
    for key, rows in claims.items():
        if any(len(uses[mid]) != 1 for mid in key[:2]):
            for *_,entry in rows:
                entry["status"]="MULTIPLE_CONNECTIONS_CONFLICT_NO_COMPONENT_CONSUMED"
            continue
        m,d,w,*_=rows[0]
        unique={_digest(r[3]):r[3] for r in rows}
        combined=_composite(m,d,w,list(unique.values()),corpus,_material_reports(result,m,d,w,corpus))
        replaced[m["model_id"]]=combined
        consumed.update(key[:2])
        for *_,entry in rows:
            entry.update({"connected":True,"status":"EXACT_SOURCE_LINK_COMPOSED",
                          "composite_model_id":combined["model_id"]})
    output=[]
    for model in models:
        mid=model["model_id"]
        if mid in replaced:
            output.append(replaced[mid])
        elif mid not in consumed:
            output.append(model)
    return output,{"candidate_connections":audit,
                  "composed_model_ids":[m["model_id"] for m in output if m.get("adapter")=="COMPOSITE"],
                  "replaced_component_ids":sorted(consumed),
                  "unmatched_or_conflicting_original_models_preserved":True,
                  "no_link_inferred_from_same_case":True,
                  "no_automatic_external_action":True}


def _native_output(output, tag):
    """For a component's own declared dependencies, restore original IDs."""
    out=deepcopy(output)
    for opt in out.get("options") or []:
        for k in ("option_id","procedural_role"):
            if isinstance(opt.get(k),str) and opt[k].startswith(tag+"::"):
                opt[k]=opt[k][len(tag)+2:]
        for k in ("conditions","changes"):
            opt[k]={x[len(tag)+2:] if x.startswith(tag+"::") else x:v for x,v in opt[k].items()
                    if x.startswith(tag+"::")}
        opt.pop("component_model_id",None)
    out.pop("component_model_id",None)
    out.pop("linked_task_window_review",None)
    return out


def _adapted_output(out, tag, part):
    out=deepcopy(out)
    out["component_model_id"]=part["model_id"]
    for opt in out.get("options") or []:
        opt["option_id"]=_prefix(tag,opt["option_id"])
        opt["procedural_role"]=_prefix(tag,opt["procedural_role"])
        opt["component_model_id"]=part["model_id"]
        for k in ("conditions","changes"):
            opt[k]={_prefix(tag,x):v for x,v in opt[k].items()}
    return out


def dynamic_calculate(model, provider_name, values, dependency_outputs):
    """Run actual component calculators with exact scoped declared input."""
    task=model["linked_task_window"]
    restart=model["linked_restart_condition"]
    actor=model["linked_subject"]
    if provider_name == CROSS_WINDOW:
        local_task=task.split("::",1)[1]
        report_state=(dependency_outputs["LIFECYCLE::LIFE_REPORT"].get("report_input_state") or {})
        if report_state.get(local_task) != values[task]:
            raise AssertionError("XIANTIAN_COMPOSITE_REPORT_TASK_STATE_INCOHERENT")
        return {"options":[],"effects":[{"kind":"LINKED_TASK_WINDOW_CONDITIONAL_GATE",
            "task_open":values[task]==1,"actor_ref":actor,"connection_proof_ref":"definition.connection_source_proofs",
            "no_legal_right_concluded":True}],
            "task_open":values[task]==1,"no_legal_right_loss":True}
    if provider_name == CROSS_MATERIAL_PROVIDER:
        request="DOSSIER::REQUEST_OPEN"; material="DOSSIER::MATERIAL_RESPONSE"
        if (dependency_outputs["DOSSIER::HANDLER"].get("round_state") or {}).get("REQUEST_OPEN") != values[request]:
            raise AssertionError("XIANTIAN_COMPOSITE_MATERIAL_REPORT_UPSTREAM_INCOHERENT")
        options=[]
        if values[CROSS_MATERIAL_ACCEPTED]==1 and values[CROSS_MATERIAL_APPLIED]==0 and values[request]==1 and values[material]==0:
            for r in model["later_same_scope_material_reports"]:
                options.append({"option_id":"CROSS::APPLY_MATERIAL_REPORT:"+r["report_id"],
                    "actor_ref":r["handler_actor_id"],"procedural_role":CROSS_MATERIAL_PROVIDER,
                    "conditions":{CROSS_MATERIAL_ACCEPTED:1,CROSS_MATERIAL_APPLIED:0,request:1,material:0},
                    "changes":{material:1,CROSS_MATERIAL_APPLIED:1},
                    "description":"仅在本轮假设接受具证同卷批同件补交报告后，演算材料回应位；不证明实收，不自动产生法律效果。",
                    "source_refs":r["source_doc_ids"],"report_id":r["report_id"],"decision_owner":"USER","no_external_action":True})
        return {"options":options,"effects":[{"kind":"LATER_SAME_SCOPE_MATERIAL_REPORT_CONDITIONAL_REVIEW",
            "source_report_ids":[r["report_id"] for r in model["later_same_scope_material_reports"]],
            "actual_receipt_not_proved":True,"repeated_report_not_new_event":True,
            "independent_legal_effect_not_proved":True}]}
    if provider_name == CROSS_RESTART:
        material="DOSSIER::MATERIAL_RESPONSE"; reason="DOSSIER::REASON_RESPONSE"
        handler=dependency_outputs["DOSSIER::HANDLER"]
        continuation=dependency_outputs["LIFECYCLE::REVIEW_CONTINUATION"]
        local_task=task.split("::",1)[1]
        states=[e.get("task_windows") or {} for e in continuation["effects"]
                if e.get("kind")=="LIFECYCLE_TASK_WINDOW_ONLY"]
        if (handler.get("round_state") != {"REQUEST_OPEN":values["DOSSIER::REQUEST_OPEN"],
                                          "ROUND_CLOSED":values["DOSSIER::ROUND_CLOSED"]} or
            len(states)!=1 or states[0].get(local_task)!=values[task]):
            raise AssertionError("XIANTIAN_COMPOSITE_UPSTREAM_TASK_WINDOW_INCOHERENT")
        # Reply is a conditional, simulated material window, not evidence
        # acquired in real life. A separate qualifying condition must still
        # be verified to enable the original lifecycle restart action.
        objective_pause=model.get("lifecycle_report_kind")=="OBJECTIVE_PAUSE"
        candidate=objective_pause and values[task]==0 and values[material]==1
        options=[]
        if candidate and values[restart]==0:
            options.append({"option_id":"CROSS::VERIFY_RESTART_CONDITION_AFTER_MATERIAL",
                "actor_ref":actor,"procedural_role":CROSS_RESTART,
                "conditions":{task:0,material:1,restart:0},"changes":{restart:1},
                "description":"假设新回复实物经重新入库核证并独立满足相应重启条件后，可进入重启条件分支；不是实际确认。",
                "no_external_action":True,"source_refs":model["evidence_refs"],
                "decision_owner":"USER"})
        return {"options":options,"effects":[{"kind":"LINKED_RESPONSE_RESTART_CANDIDATE",
            "actor_ref":actor,"simulated_material_response":values[material]==1,
            "simulated_reason_response":values[reason]==1,
            "possible_restart_review":candidate,
            "lifecycle_report_kind":model.get("lifecycle_report_kind"),
            "non_objective_pause_material_does_not_supply_restart_condition":not objective_pause,
            "separate_legal_agreement_or_voluntary_restart_condition_pending":not objective_pause,
            "independent_restart_condition_hypothesis":values[restart],
            "original_lifecycle_option_follows_its_own_conditions":True,
            "no_legal_right_or_actual_material_acquisition_proved":True,
            "connection_proof_ref":"definition.connection_source_proofs"}]}
    tag, name=provider_name.split("::",1)
    part=next(m for m in model["component_models"] if m["adapter"]==tag)
    if tag == "DOSSIER":
        import dossier_responsibility_review as adapter
    elif tag == "LIFECYCLE":
        import xiantian_lifecycle as adapter
    elif tag == "DOCKET":
        import docket_intake as adapter
    else:
        raise AssertionError("XIANTIAN_COMPOSITION_ADAPTER_NOT_REGISTERED")
    spec=part["providers"][name]
    inputs={d:values[_prefix(tag,d)] for d in spec["reads"]}
    upstream={n:_native_output(dependency_outputs[_prefix(tag,n)],tag) for n in spec["depends_on"]}
    out=_adapted_output(adapter.dynamic_calculate(part,name,inputs,upstream),tag,part)
    if tag=="DOSSIER" and name in ("REQUESTER","COUNTERPARTY_JOINT"):
        paused=values[task]==0
        if dependency_outputs[CROSS_WINDOW]["task_open"] != (not paused):
            raise AssertionError("XIANTIAN_COMPOSITE_TASK_GATE_INCOHERENT")
        kept=[]; limited=[]
        for option in out.get("options") or []:
            oid=option["option_id"]
            # Only the linked requester and joint actions requiring that
            # requester's active review are gated. Independent counterparty
            # and handler actions remain conditional options.
            affected=(name=="REQUESTER" or option.get("procedural_role")=="DOSSIER::BOTH_PARTIES")
            if affected and paused:
                limited.append(oid)
            else:
                if affected:
                    option["conditions"][task]=1
                kept.append(option)
        out["options"]=kept
        out["linked_task_window_review"]={"task_dimension":task,"task_open":not paused,
            "conditionally_unavailable_task_option_ids":limited,
            "connection_proof_ref":"definition.connection_source_proofs",
            "not_a_loss_of_legal_rights":True,
            "all_static_branches_preserved":True}
        # Preserve native effects but explicitly mark task-window-limited
        # effects rather than presenting them as available while paused.
        for effect in out.get("effects") or []:
            if _prefix(tag,str(effect.get("option_id"))) in limited:
                effect["conditional_task_window_available"]=False
                effect["limited_by_linked_task_window"]=True
    return out
