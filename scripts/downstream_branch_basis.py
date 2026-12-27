"""Actual downstream branch calculation bases; no new truth, law or ranking.

The sole existing terminal branch inventory is preserved. Each row points to
the real source record, canonical actions, supplied corpus locations, actual
provider-return receipts, branch-specific official-law retrieval, and typed
fact/governance records. A source report, legal candidate, conditional option,
or computational dependency is not a merits finding or actual social power.
"""
from collections import Counter, defaultdict
from copy import deepcopy
from hashlib import sha256
import json

from machine_context_corpus import capsule

CONTRACT_ID = "JWZ_DOWNSTREAM_BRANCH_BASIS_V1"
POLICY = {"decision_owner": "USER", "selected_branch_id": None, "user_judgment": None,
          "no_model_selection_ranking_or_probability": True,
          "source_reports_and_hypotheses_not_findings": True,
          "no_identity_or_resource_strength_score": True,
          "no_new_legal_applicability_or_external_action": True,
          "missing_source_or_rule_preserved_unknown": True}
DOCUMENTED_FIELDS = ("legal_subject_nature", "procedural_identity", "organization_legal_form",
                     "statutory_office", "organization_role", "office_term", "statutory_authority",
                     "delegated_authority", "registered_capital", "documented_assets",
                     "documented_financial_resources", "documented_negotiation_mandate")
REAL_CONTEXT_FIELDS = ("transaction_id", "contract_id", "agreement_id", "underlying_asset_id",
                       "dispute_id", "matter_id", "engagement_id", "retainer_id", "benefit_flow_id",
                       "evidence_chain_id", "professional_org_id", "law_firm_id", "organization_root_id",
                       "knowledge_record_refs", "continuing_duties", "contract_signed_at",
                       "agreement_signed_at", "agreed_start_at", "actual_performance_at",
                       "performance_start_at", "preparation_period", "engagement_start_at",
                       "engagement_end_at", "signatory_ids", "documented_cost", "documented_costs",
                       "documented_resources", "documented_constraint", "documented_constraints")
# These are source-observation categories, not a score, ranking or causal proof.
OBS_DIMENSIONS = {"DUTY":"DUTY_OR_AUTHORITY", "AUTH_SCOPE":"DUTY_OR_AUTHORITY",
                  "PRIOR_KNOWLEDGE":"INFORMATION_OR_TIMING", "AVAILABLE_CHOICE":"CONCRETE_OPPORTUNITY",
                  "ACTUAL_SELECTION":"RECORDED_BEHAVIOR", "CORRECTION_REQUEST":"RECORDED_BEHAVIOR",
                  "DIRECTIONAL_EFFECT":"POSSIBLE_RIGHT_OR_BURDEN_EFFECT", "LAWFUL_RESTRICTION":"LEGAL_CONSTRAINT",
                  "SYSTEM_EXPORT":"SYSTEM_CONSTRAINT", "MANAGEMENT_ERROR":"ORGANIZATIONAL_CONSTRAINT",
                  "ARCHIVE_ABSENCE":"MATERIAL_AVAILABILITY_REPORT", "DELIVERY_OMISSION":"MATERIAL_AVAILABILITY_REPORT",
                  "ORDER_EXPECTED":"PROCEDURAL_ORDER", "ORDER_OBSERVED":"PROCEDURAL_ORDER"}


def _digest(v):
    return sha256(json.dumps(v,ensure_ascii=False,sort_keys=True,default=str,separators=(",",":")).encode()).hexdigest()


def _get(root,path):
    for k in path:
        if isinstance(root,dict):
            if k not in root: return None
            root=root[k]
        elif isinstance(root,list) and type(k) is int and 0<=k<len(root):
            root=root[k]
        else:
            return None
    return root


def _list(v):
    return v if isinstance(v,list) else []


def _ref(origin,path,value):
    return {"origin":origin,"path":list(path),"source_record_sha256":_digest(value)}


def _pointer(path,value):
    return _ref("terminal",path,value)


def _paths_for(branch,action):
    return (branch.get("original_paths_by_exact_action") or {}).get(action,{}) or {}


def _trace_index(trace,result,terminal,verified=None):
    """Match returned exact output prefixes to final immutable source record.

    Runtime call receipts may point to a projection that was later enriched;
    those are reported as such, never silently promoted to exact ownership.
    """
    lookup=defaultdict(list)
    calls=trace.get("calls",[]) if isinstance(trace,dict) else _list(trace)
    prior={} if verified is None else dict(verified)
    for c in calls:
        if not isinstance(c,dict):continue
        for o in _list(c.get("outputs")):
            origin,path=o.get("origin"),o.get("path")
            if origin not in ("result","terminal") or not isinstance(path,list):continue
            key=(origin,tuple(path))
            if key not in prior:
                import downstream_provider_trace as provider
                raw=provider._get(result if origin=="result" else terminal,path)
                prior[key]=provider._digest(raw) if raw is not provider._MISSING else None
            claimed=o.get("sha256")
            same=bool(claimed and claimed==prior[key])
            lookup[key].append({"call_id":c.get("call_id"),"provider_id":c.get("provider_id"),
               "parent_call_id":c.get("parent_call_id"),"entry_order":c.get("entry_order"),
               "exit_order":c.get("exit_order"),"source_file_sha256":c.get("source_file_sha256"),
               "function_source_sha256":c.get("function_source_sha256"),
               "output_origin":origin,"output_path":list(path),"observed_output_sha256":claimed,
               "output_method":o.get("method"),"receipt_sha256":claimed,
               "final_output_sha256":prior[key],
               "binding_status":("EXACT_FINAL_OUTPUT_PREFIX_RECEIPT" if same else
                                  "OUTPUT_PREFIX_CHANGED_OR_UNVERIFIED_AFTER_CALL"),
               "producer_exclusivity_not_established_by_prefix":True})
    return lookup


def _trace_for(lookup,loc):
    path=loc["path"]; origin=loc["origin"]
    candidates=[c for i in range(len(path),-1,-1) for c in lookup.get((origin,tuple(path[:i])),[])]
    exact=[c for c in candidates if c["binding_status"]=="EXACT_FINAL_OUTPUT_PREFIX_RECEIPT"]
    # Most specific exact returned prefix. Retain the distinct upstream calls
    # at that depth; a wrapper is not misrepresented as the exclusive owner.
    depth=max((len(c["output_path"]) for c in exact),default=-1)
    direct=[c for c in exact if len(c["output_path"])==depth]
    pending=[c for c in candidates if c["binding_status"]!="EXACT_FINAL_OUTPUT_PREFIX_RECEIPT"]
    return {"status":"EXACT_RUNTIME_OUTPUT_PREFIX_LINKED" if direct else "PROVIDER_OUTPUT_LINK_UNKNOWN",
            "matched_receipts":direct,"changed_or_unverified_receipts":pending,
            "upstream_exact_prefix_call_ids":[c["call_id"] for c in exact if len(c["output_path"])<depth],
            "no_unobserved_provider_execution_inferred":True}


class _CorpusLocations:
    """Resolve existing whole-document and exact original offsets only."""
    def __init__(self, corpus):
        self.src={d["doc_id"]:d for d in corpus.get("sources",[])}
        self.roots=defaultdict(list)
        self.fields={}
        for d in self.src.values():
            self.roots[d["source_root"]].append(d["doc_id"])
            for f in d.get("machine_fields",[]):self.fields[(d["doc_id"],f["field_id"])]=f
        self.registry={}
        self.cache={}
        self.documents={}
    def doc(self, did):
        d=self.src.get(did)
        if not d:return None
        if did not in self.documents:
            self.documents[did]={"doc_id":did,"source_root":d["source_root"],
                "source_case_id":d.get("case_id"),"intake_path":d.get("intake_path"),
                "reported_version":d.get("reported_version"),"reported_acquisition_batch_links":d.get("reported_acquisition_batch_links"),
                "page_scope":d.get("page_scope"),"fields":[{"field_id":f["field_id"],"field_sha256":f["content_sha256"]} for f in d["machine_fields"]],
                "source_scope":"SUPPLIED_MACHINE_REPRESENTATION_ONLY","authenticity_or_legal_truth_not_independently_proved":True}
        return did
    def resolve(self,did,fid,start,end,expected=None):
        d=self.src.get(did);f=self.fields.get((did,fid))
        if not d or not f or type(start) is not int or type(end) is not int:return None
        text=f["exact_supplied_text"]
        if not 0<=start<end<=len(text) or (expected is not None and text[start:end]!=expected):return None
        key=(did,fid,start,end)
        if key not in self.cache:
            c=capsule(d,f,start,end)
            k=c["context_sha256"];self.cache[key]=k
            self.registry[k]={x:deepcopy(c.get(x)) for x in
                ("context_sha256","doc_id","source_root","source_field","field_id","field_sha256",
                 "start","end","utf8_byte_start","utf8_byte_end","sha256","original_page_numbers",
                 "section","parent_section","speaker_role","evidence_function","full_context_ref")}
            self.registry[k]["exact_text_lookup"]={"origin":"terminal","path":"machine_context_intake.sources[].machine_fields[].exact_supplied_text","start":start,"end":end}
            self.registry[k]["source_role_or_legal_truth_not_proved"]=True
        self.doc(did)
        return self.cache[key]
    def branch_hit(self,h):
        k=self.resolve(h.get("doc_id"),h.get("field_id"),h.get("start"),h.get("end"),h.get("exact_hit"))
        if not k:return {"original_context_sha256":h.get("context_sha256"),"status":"SOURCE_SPAN_UNRESOLVED"}
        r=self.registry[k]
        agrees=all(h.get(x)==r.get(x) for x in ("source_root","section","speaker_role","evidence_function","utf8_byte_start","utf8_byte_end"))
        return {"original_context_sha256":h.get("context_sha256"),"current_context_sha256":k,
                "status":"EXACT_CORPUS_POSITION_AND_ROLE_REVERIFIED" if agrees else "SOURCE_ROLE_OR_CONTEXT_CONFLICT_PENDING"}
    def action_text(self,did,text):
        d=self.src.get(did)
        if not d or not isinstance(text,str) or not text.strip():return None
        f=next((x for x in d["machine_fields"] if x.get("field")=="body"),None)
        if not f:return None
        b=f["exact_supplied_text"];i=b.find(text)
        # Entire original action description, restricted to its own evidence
        # document, unique occurrence. Not a keyword search or inference.
        if i<0 or b.find(text,i+1)>=0:return None
        return self.resolve(did,f["field_id"],i,i+len(text),text)
    def observation(self,a):
        if not isinstance(a,dict):return None
        did=a.get("doc_id");d=self.src.get(did)
        if not d or d["source_root"]!=a.get("source_root"):return None
        f=next((x for x in d["machine_fields"] if x.get("field")=="body"),None)
        if not f:return None
        start,end=a.get("start"),a.get("end")
        if type(start) is not int or type(end) is not int or not 0<=start<end<=len(f["exact_supplied_text"]):return None
        text=f["exact_supplied_text"][start:end]
        if a.get("exact_sha256") and sha256(text.encode("utf-8")).hexdigest()!=a["exact_sha256"]:return None
        if a.get("exact") is not None and a["exact"]!=text:return None
        return self.resolve(did,f["field_id"],start,end,text)


def _governance_action(a,ai,result,locations,context_by_action,context_edges,profiles,duties,powers):
    aid=a["action_id"]; case=a.get("case_id"); actors=set(a.get("actor_ids") or [])
    refs=[did for did in (a.get("evidence_refs") or []) if locations.doc(did)]
    exact=[k for did in refs if (k:=locations.action_text(did,a.get("original_human_context")))]
    context_ref=None;context_row=context_by_action.get(aid)
    if context_row:
        i,row=context_row
        if row.get("source_record_digest")==a.get("source_record_digest"):
            context_ref=_ref("result",["real_world_fact_context_network","fact_context_rows",i],row)
    edge_refs=[]
    for eid in (a.get("fact_context_relation_edge_ids") or []):
        hit=context_edges.get(eid)
        if hit:
            i,row=hit
            if (aid in (row.get("from_action_id"),row.get("to_action_id")) and
                (row.get("source_action_digests") or {}).get(aid)==a.get("source_record_digest")):
                edge_refs.append({**_ref("result",["real_world_fact_context_network","fact_context_edges",i],row),
                                  "relation_type":row.get("relation_type"),"proof_state":row.get("link_proof_state"),
                                  "temporal_relation":row.get("temporal_relation"),"not_causal_or_joint_intent_proof":True})
    profile_refs=[]
    for actor in sorted(actors):
        hit=profiles.get(actor)
        if not hit:continue
        i,p=hit
        if case not in (p.get("case_ids") or []):continue
        for field in DOCUMENTED_FIELDS:
            f=(p.get("fields") or {}).get(field) or {}
            for j,o in enumerate(_list(f.get("observations"))):
                if not o.get("source_span_verified"):continue
                doc=locations.src.get(o.get("doc_id"))
                if not doc or doc.get("case_id")!=case:continue
                ctx=locations.observation(o)
                if ctx:
                    profile_refs.append({"actor_id":actor,"field":field,"observation_status":o.get("status"),
                        "profile_field_status":f.get("status"),"context_sha256":ctx,
                        "observation_ref":_ref("result",["docket_subject_review","actor_profiles",i,"fields",field,"observations",j],o),
                        "reported_value":o.get("value"),"unit":o.get("unit"),"observed_at":o.get("observed_at"),
                        "legal_relevance_declared":bool(o.get("legal_relevance_declared")),
                        "time_match_to_act_and_truth_not_established":True,
                        "not_a_general_strength_or_influence_metric":True})
    duty_refs=[]
    for i,d in duties.get(aid,[]):
        if d.get("actor_id") not in actors:continue
        duty_refs.append({**_ref("result",["role_duty_obligation_audit","duty_ledger",i],d),
                          "operator_id":d.get("operator_id"),"actor_id":d["actor_id"],
                          "duty_legal_status":d.get("duty_legal_status"),"duty_is_established":d.get("duty_is_established") is True})
    power_refs=[]
    for i,p in powers.get(aid,[]):
        actor=p.get("actor_id")
        # A local role alone cannot name another person. Accept only the
        # exact canonical event and actor, or that event's unique source-
        # scoped local actor alias as retained in the action itself.
        possible=set()
        for p0 in (a.get("actor_roles_at_action") or []):
            for role in p0 if isinstance(p0,list) else [p0]:
                if isinstance(role,dict) and role.get("case_id")==case and role.get("local_actor_id")==actor:
                    possible.update(x for x in actors if x==actor or x==str(case)+"::"+str(actor))
        if actor in actors:possible.add(actor)
        if len(possible)!=1:continue
        source_ids=[did for did in p.get("evidence_refs") or [] if did in refs]
        if not source_ids:continue
        power_refs.append({"actor_id":next(iter(possible)),"act_id":p.get("act_id"),
            "source_doc_ids":source_ids,"power_record_ref":_ref("result",["public_power_authority_audit","records",i],p),
            "power_source_status":(p.get("power_source") or {}).get("status"),
            "opportunity_to_exercise_right_recorded":p.get("opportunity_to_exercise_right") is not None,
            "source_authority_and_actual_exercise_not_equated":True})
    world=a.get("real_world_context") or {}
    context_fields=[k for k in REAL_CONTEXT_FIELDS if k in world and world[k] not in (None,"",[])]
    return {"action_id":aid,"original_action_ref":_ref("result",["origin_master_action_ledger","actions",ai],a),
            "original_record_sha256":a.get("source_record_digest"),"case_id":case,"actor_ids":list(a.get("actor_ids") or []),
            "recorded_occurred_at":a.get("occurred_at"),"attribution_state":a.get("attribution_state"),
            "source_root":a.get("source_root"),"original_evidence_doc_ids":refs,
            "unresolved_original_evidence_refs":[x for x in a.get("evidence_refs") or [] if x not in refs],
            "unique_complete_original_action_text_context_ids":exact,
            "source_position_status":"EXACT_ACTION_DESCRIPTION_OCCURRENCE" if exact else "ACTION_RECORD_EXISTS_ORIGINAL_TEXT_POSITION_UNKNOWN",
            "action_fields_used_not_merits":{k:_ref("result",["origin_master_action_ledger","actions",ai,k],a[k])
                for k in ("actor_roles_at_action","capacity_relations","choice_made","choice_voluntariness",
                          "knowledge_or_instruction_links","source_right_or_power_ids","duty_legal_norm_binding_ids","original_human_context")
                if a.get(k) not in (None,"",[])},
            "fact_context_ref":context_ref,"exact_context_relation_refs":edge_refs,
            "documented_actor_profile_refs_only_source_reports":profile_refs,
            "exact_action_actor_duty_refs":duty_refs,
            "exact_action_actor_public_power_refs":power_refs,
            "reported_real_world_condition_fields":{k:_ref("result",["origin_master_action_ledger","actions",ai,"real_world_context",k],world[k]) for k in context_fields},
            "limitations":["事实总账原记载及所供文本定位不等于法定真实性或裁断；独立作用和现实资源影响需证据",
                           "同案/同一人不自动证明职责、权源、资源可用性、意愿、强弱或因果"]}


def _law_request_index(result):
    res=((result.get("legal_authority_universe") or {}).get("official_article_resolution") or {})
    idx={}
    for i,q in enumerate(_list(res.get("requests"))):
        sid=q.get("source_request_id")
        if not sid or sid in idx:raise AssertionError("DOWNSTREAM_DUPLICATE_OR_MISSING_OFFICIAL_ARTICLE_REQUEST_ID")
        idx[sid]=(i,q)
    return idx


def _law_basis(branch,raw,bpath,law_index,law_records):
    aids={a["action_id"] for a in branch.get("original_actions",[])}
    direct_ids={raw.get("official_article_request_id"),raw.get("source_request_id")}
    direct_review=raw.get("review_id")
    routes={raw.get(k) for k in ("candidate_route","candidate_law_route","candidate_legal_route") if isinstance(raw.get(k),str)}
    direct_paths={raw.get(k) for k in ("path_id","existing_path_id") if isinstance(raw.get(k),str)}
    reqs=[]
    for rid,(i,q) in law_index.items():
        aid=q.get("action_id")
        if aid not in aids:continue
        mode=None
        if rid in direct_ids or (direct_review and direct_review==q.get("review_id")):
            mode="EXACT_REQUEST_OR_REVIEW_ID_AND_ACTION"
        elif q.get("candidate_route") in routes:
            mode="EXACT_ROUTE_ID_AND_ACTION"
        elif direct_paths.intersection(q.get("linked_event_liability_path_ids") or []):
            mode="EXACT_REQUEST_ACTION_AND_EXPLICIT_RESPONSIBILITY_PATH_RESEARCH_ONLY"
        if not mode:continue
        text=q.get("article_text");prov=q.get("source_provenance") or {}
        if text and (not prov.get("original_sha256") or sha256(text.encode("utf-8")).hexdigest()!=prov.get("article_sha256")):
            raise AssertionError("DOWNSTREAM_OFFICIAL_ARTICLE_RECORD_FINGERPRINT_DRIFT")
        if rid not in law_records:
            law_records[rid]={"request_id":rid,"record_ref":_ref("result",["legal_authority_universe","official_article_resolution","requests",i],q),
                "instrument_title":q.get("instrument_title"),"article_id":q.get("article_id"),
                "jurisdiction":q.get("jurisdiction"),"occurrence_date":q.get("occurrence_date"),
                "retrieval_status":q.get("retrieval_status"),"citation_status":q.get("citation_status"),
                "official_search_url":q.get("official_search_url"),"source_provenance":deepcopy(prov),
                "original_text_ref":_ref("result",["legal_authority_universe","official_article_resolution","requests",i,"article_text"],text) if text else None,
                "text_status":"EXISTING_OFFICIAL_ARTICLE_TEXT_HASH_VERIFIED_BEHAVIOR_TIME_APPLICABILITY_PENDING" if text else "OFFICIAL_ORIGINAL_TEXT_UNKNOWN_OR_NOT_FETCHED",
                "actual_applicability_not_inferred":True}
        reqs.append({"request_id":rid,"link_status":mode})
    laws=branch.get("authority_and_behavior_time_version") or {}
    candidates=[{**_pointer(bpath+["authority_and_behavior_time_version",k],v),"field":k,
                 "status":"EXISTING_PROVIDER_LAW_CANDIDATE_OR_LOCATOR_NOT_INDEPENDENT_FULL_TEXT"}
                 for k,v in laws.items() if v not in (None,"",[],{})]
    condition=branch.get("conditions_and_statutory_gates") or {}
    elements=[]
    for j,e in enumerate(_list(condition.get("all_registered_element_inquiries"))):
        if e.get("law"):
            elements.append({**_pointer(bpath+["conditions_and_statutory_gates","all_registered_element_inquiries",j,"law"],e["law"]),
                             "source_inquiry_id":e.get("source_inquiry_id"),"status":"REGISTERED_ELEMENT_LAW_CANDIDATE_NOT_APPLICABILITY"})
    u=condition.get("unmatched_element_inquiry") or {}
    if u.get("law"):
        elements.append({**_pointer(bpath+["conditions_and_statutory_gates","unmatched_element_inquiry","law"],u["law"]),
                         "source_inquiry_id":u.get("source_inquiry_id"),"status":"UNMATCHED_REGISTERED_ELEMENT_LAW_CANDIDATE"})
    anchors=[]
    for j,a in enumerate(_list((branch.get("recorded_support_or_source_leads") or {}).get("verbatim_law_anchors"))):
        if not isinstance(a,dict) or not a.get("text"):continue
        anchors.append({**_pointer(bpath+["recorded_support_or_source_leads","verbatim_law_anchors",j],a),
            "anchor_id":a.get("anchor_id"),"source":a.get("source"),"article":a.get("article"),
            "text_sha256":sha256(a["text"].encode("utf-8")).hexdigest(),
            "status":"EXISTING_PROVIDER_VERBATIM_EXCERPT_NOT_INDEPENDENT_WHOLE_ARTICLE_OR_EVENT_VERSION_PROOF"})
    fetched=any(law_records[x["request_id"]]["original_text_ref"] for x in reqs)
    return {"status":"EXACT_BRANCH_LINKED_OFFICIAL_ARTICLE_TEXT_AVAILABLE_VERSION_PENDING" if fetched else
                     "OFFICIAL_FULL_ARTICLE_AND_EVENT_TIME_APPLICABILITY_UNKNOWN",
            "exact_official_article_request_refs":reqs,"provider_law_candidate_refs":candidates,
            "registered_element_law_refs":elements,"existing_verbatim_excerpt_refs":anchors,
            "application_conditions_ref":_pointer(bpath+["conditions_and_statutory_gates"],condition),
            "no_nearby_case_action_or_general_law_inherited_as_applicable":True}


def _branch_observations(branch,bpath,locations):
    support=branch.get("recorded_support_or_source_leads") or {}
    rows=[]
    for j,o in enumerate(_list(support.get("supporting_or_relevant_observations"))):
        if not isinstance(o,dict):continue
        k=locations.observation(o.get("source_anchor"))
        aid=(o.get("canonical_action_binding") or {}).get("action_id")
        rows.append({"observation_ref":_pointer(bpath+["recorded_support_or_source_leads","supporting_or_relevant_observations",j],o),
                     "dimension":OBS_DIMENSIONS.get(o.get("kind"),"OTHER_RECORDED_OBSERVATION"),
                     "observation_kind":o.get("kind"),"actor_id":o.get("actor_id"),
                     "exact_canonical_action_binding_id":aid,"event_date":o.get("event_date"),
                     "context_sha256":k,"status":"SOURCE_ANCHORED_REPORTED_NOT_ADJUDICATED" if k else "SOURCE_OR_ROLE_PENDING",
                     "observational_effect_not_legal_liability_or_actual_strength":True})
    return rows


def _dynamic_runtime_rows(dynamic):
    """Independently verify index registrations against actual state receipts."""
    rows={}
    for mi,m in enumerate(_list(dynamic.get("models"))):
        mid=m["model_id"]; bindings={x["branch_id"]:x for x in _list((m.get("definition") or {}).get("downstream_route_bindings"))}
        if not bindings:continue
        retained={bid:{"state_ids":[],"state_row_shas":[],"transition_ids":[],
                       "effects":[],"windows":[]} for bid in bindings}
        binding_hashes={bid:_digest(b) for bid,b in bindings.items()}
        for si,s in enumerate(_list(m.get("states"))):
            rr=s.get("downstream_condition_reviews")
            receipt=s.get("downstream_review_receipt") or {}
            if not isinstance(rr,list) or receipt.get("downstream_review_output_sha256")!=_digest(rr):
                raise AssertionError("DOWNSTREAM_BRANCH_ACTUAL_REVIEW_RECEIPT_DRIFT")
            byid={r["branch_id"]:r for r in rr}
            if len(byid)!=len(rr) or set(byid)!=set(bindings):
                raise AssertionError("DOWNSTREAM_BRANCH_ACTUAL_REVIEW_STATE_COVERAGE_DRIFT")
            for bid,r in byid.items():
                binding=bindings[bid]
                if (r.get("source_record_sha256")!=binding.get("source_record_sha256") or
                    r.get("exact_binding_sha256")!=binding_hashes[bid] or
                    r.get("source_epoch_sha256")!=s.get("source_root_namespace_sha256")):
                    raise AssertionError("DOWNSTREAM_BRANCH_ACTUAL_REVIEW_SOURCE_BINDING_DRIFT")
                retained[bid]["state_ids"].append(s["state_id"])
                retained[bid]["state_row_shas"].append(_digest(r))
        for edge in _list(m.get("transitions")):
            for d in _list(edge.get("downstream_review_changes")):
                bid=d["branch_id"]
                if bid not in retained:raise AssertionError("DOWNSTREAM_BRANCH_ACTUAL_REVIEW_EDGE_OUTSIDE_BINDING")
                retained[bid]["transition_ids"].append(edge["transition_id"])
                if d["conditional_effect_changed"]:retained[bid]["effects"].append(edge["transition_id"])
                if d["role_window_deltas"]:retained[bid]["windows"].append(edge["transition_id"])
        for bid,b in bindings.items():
            val=retained[bid]
            rows[(mid,bid)]={"model_id":mid,"model_path":["xiantian_dynamic_conduction","models",mi],
                "source_record_sha256":b["source_record_sha256"],"exact_binding_sha256":_digest(b),
                "expanded_state_count":len(val["state_ids"]),"changed_transition_count":len(val["transition_ids"]),
                "frontier_count":len(m.get("frontier") or []),"state_ids":val["state_ids"],
                "ordered_state_result_sha256":_digest(list(zip(val["state_ids"],val["state_row_shas"]))),
                "changed_transition_ids":val["transition_ids"],
                "conditional_effect_transition_ids":val["effects"],
                "role_window_transition_ids":val["windows"],
                "conditional_effect_transition_count":len(val["effects"]),
                "role_window_transition_count":len(val["windows"]),
                "trace_only_transition_count":len(val["transition_ids"])-len(val["effects"]),
                "actual_calculation_field":"states[].downstream_condition_reviews[branch_id]",
                "actual_receipt_field":"states[].downstream_review_receipt",
                "actual_changes_field":"transitions[].downstream_review_changes"}
    return rows


SCOPED_REVIEW_FIELDS=("fee_payment_or_refund","real_world_constraints","constraints_status",
                     "opportunity_to_exercise_right","actual_opportunity","statutory_duties","duty_candidates","power_source",
                     "actual_action","duty_legal_status","actual_cost","fee_amount",
                     "documented_cost","documented_resources","documented_constraints",
                     "actual_behavior","behavior_time_authority_candidates","lawful_restriction",
                     "procedural_validity","document_requirements","evidence_required")


def _governance_dimensions(aids,action_records,observations,raw_dict,origin,source_path):
    dimensions=("DUTY_OR_AUTHORITY","RECORDED_BEHAVIOR","INFORMATION_OR_TIMING","CONCRETE_OPPORTUNITY",
                "OBJECTIVE_CONSTRAINT_OR_COST","DOCUMENTED_RESOURCE_OR_MANDATE","INSTITUTIONAL_RELATION",
                "LEGAL_OR_SYSTEM_BOUNDARY","POSSIBLE_RIGHT_OR_BURDEN_EFFECT","MATERIAL_AND_PROCEDURAL_ACCESS")
    rows={k:{"dimension":k,"action_basis_ids":[],"anchored_observation_context_ids":[],
             "branch_provider_condition_refs":[],"source_report_not_actual_power_or_legal_finding":True}
          for k in dimensions}
    def add(cat,aid):
        if aid not in rows[cat]["action_basis_ids"]:rows[cat]["action_basis_ids"].append(aid)
    for aid in aids:
        a=action_records[aid]
        if a["unique_complete_original_action_text_context_ids"]:add("RECORDED_BEHAVIOR",aid)
        fields=a["action_fields_used_not_merits"]
        if a["recorded_occurred_at"] or fields.get("knowledge_or_instruction_links"):add("INFORMATION_OR_TIMING",aid)
        if a["exact_action_actor_duty_refs"] or a["exact_action_actor_public_power_refs"]:add("DUTY_OR_AUTHORITY",aid)
        if a["exact_context_relation_refs"] or a["reported_real_world_condition_fields"]:add("INSTITUTIONAL_RELATION",aid)
        for p in a["documented_actor_profile_refs_only_source_reports"]:
            cat=("DOCUMENTED_RESOURCE_OR_MANDATE" if p["field"] in
                 ("registered_capital","documented_assets","documented_financial_resources","documented_negotiation_mandate")
                 else "DUTY_OR_AUTHORITY" if p["field"] in ("statutory_office","office_term","statutory_authority","delegated_authority")
                 else "INSTITUTIONAL_RELATION")
            add(cat,aid)
    obsmap={"DUTY_OR_AUTHORITY":"DUTY_OR_AUTHORITY","INFORMATION_OR_TIMING":"INFORMATION_OR_TIMING",
            "CONCRETE_OPPORTUNITY":"CONCRETE_OPPORTUNITY","RECORDED_BEHAVIOR":"RECORDED_BEHAVIOR",
            "POSSIBLE_RIGHT_OR_BURDEN_EFFECT":"POSSIBLE_RIGHT_OR_BURDEN_EFFECT",
            "LEGAL_CONSTRAINT":"LEGAL_OR_SYSTEM_BOUNDARY","SYSTEM_CONSTRAINT":"LEGAL_OR_SYSTEM_BOUNDARY",
            "ORGANIZATIONAL_CONSTRAINT":"OBJECTIVE_CONSTRAINT_OR_COST","MATERIAL_AVAILABILITY_REPORT":"MATERIAL_AND_PROCEDURAL_ACCESS",
            "PROCEDURAL_ORDER":"MATERIAL_AND_PROCEDURAL_ACCESS"}
    for o in observations:
        cat=obsmap.get(o["dimension"])
        if cat and o.get("context_sha256") and o["context_sha256"] not in rows[cat]["anchored_observation_context_ids"]:
            rows[cat]["anchored_observation_context_ids"].append(o["context_sha256"])
    rawmap={"fee_payment_or_refund":"OBJECTIVE_CONSTRAINT_OR_COST","real_world_constraints":"OBJECTIVE_CONSTRAINT_OR_COST",
            "constraints_status":"OBJECTIVE_CONSTRAINT_OR_COST","opportunity_to_exercise_right":"CONCRETE_OPPORTUNITY",
            "actual_opportunity":"CONCRETE_OPPORTUNITY","statutory_duties":"DUTY_OR_AUTHORITY",
            "duty_candidates":"DUTY_OR_AUTHORITY","power_source":"DUTY_OR_AUTHORITY",
            "actual_cost":"OBJECTIVE_CONSTRAINT_OR_COST","fee_amount":"OBJECTIVE_CONSTRAINT_OR_COST",
            "documented_cost":"OBJECTIVE_CONSTRAINT_OR_COST","documented_resources":"DOCUMENTED_RESOURCE_OR_MANDATE",
            "documented_constraints":"OBJECTIVE_CONSTRAINT_OR_COST","lawful_restriction":"LEGAL_OR_SYSTEM_BOUNDARY",
            "procedural_validity":"LEGAL_OR_SYSTEM_BOUNDARY","document_requirements":"MATERIAL_AND_PROCEDURAL_ACCESS",
            "evidence_required":"MATERIAL_AND_PROCEDURAL_ACCESS"}
    for k,cat in rawmap.items():
        if raw_dict.get(k) not in (None,"",[],{}):
            rows[cat]["branch_provider_condition_refs"].append(_ref(origin,source_path+[k],raw_dict[k]))
    for r in rows.values():
        r["status"]=("EXACT_ACTION_OR_ANCHORED_SOURCE_REPORT_PRESENT_REVIEW_REQUIRED" if
            r["action_basis_ids"] or r["anchored_observation_context_ids"] else
            "PROVIDER_SCOPED_CONDITION_OR_REQUIREMENT_ONLY" if r["branch_provider_condition_refs"] else
            "UNKNOWN_NO_BRANCH_SPECIFIC_BASIS")
    return list(rows.values())


def build(result,terminal,provider_trace):
    return _build(result, terminal, provider_trace, None)


def _build(result,terminal,provider_trace,verified):
    """Reconstruct every original branch basis, conserving exact source IDs."""
    branches=terminal["user_decision_delivery"]["branches"]
    ids=[b["branch_id"] for b in branches]
    if len(set(ids))!=len(ids):raise AssertionError("DOWNSTREAM_BRANCH_DUPLICATE_ORIGINAL_ID")
    corpus=terminal["machine_context_intake"]
    if not corpus.get("search_open"):raise AssertionError("DOWNSTREAM_MACHINE_CORPUS_GATE_CLOSED")
    locations=_CorpusLocations(corpus)
    actions={a["action_id"]:(i,a) for i,a in enumerate(result["origin_master_action_ledger"]["actions"])}
    if len(actions)!=len(result["origin_master_action_ledger"]["actions"]):raise AssertionError("DOWNSTREAM_DUPLICATE_ACTION_ID")
    paths={p["path_id"]:p for p in result["responsibility_ledger"]}
    context=result.get("real_world_fact_context_network") or {}
    context_by_action={r["action_id"]:(i,r) for i,r in enumerate(_list(context.get("fact_context_rows")))}
    context_edges={r["edge_id"]:(i,r) for i,r in enumerate(_list(context.get("fact_context_edges")))}
    profiles={r["actor_id"]:(i,r) for i,r in enumerate(_list((result.get("docket_subject_review") or {}).get("actor_profiles")))}
    duties=defaultdict(list)
    for i,d in enumerate(_list((result.get("role_duty_obligation_audit") or {}).get("duty_ledger"))):
        for aid in d.get("actual_event_ids") or []:duties[aid].append((i,d))
    powers=defaultdict(list)
    for i,p in enumerate(_list((result.get("public_power_authority_audit") or {}).get("records"))):
        for aid in p.get("event_ids") or []:powers[aid].append((i,p))
    trace_index=_trace_index(provider_trace,result,terminal,verified)
    law_index=_law_request_index(result); law_records={}; action_records={}
    dynamic=terminal.get("xiantian_dynamic_conduction") or {}
    reviews=(dynamic.get("dependency_weight_contract") or {}).get("proposition_review") or {}
    reviewed=reviews.get("by_action",{})
    dynamic_index=dynamic.get("downstream_route_delivery_index") or {}
    dynamic_rows={x["branch_id"]:(i,x) for i,x in enumerate(_list(dynamic_index.get("rows")))}
    if dynamic_index and (set(dynamic_rows)!=set(ids) or len(dynamic_rows)!=len(dynamic_index["rows"])):
        raise AssertionError("DOWNSTREAM_DYNAMIC_ROUTE_INDEX_NOT_CONSERVED")
    runtime_rows=_dynamic_runtime_rows(dynamic)
    constitution=terminal.get('constitutional_authority_reverse') or {};constitution_rows={r['branch_id']:(j,r) for j,r in enumerate(constitution.get('branch_reverse_rows',[]))}
    if constitution and set(constitution_rows)!=set(ids):raise AssertionError('DOWNSTREAM_CONSTITUTIONAL_ALL_BRANCHES_NOT_PRESERVED')
    out=[];counts=Counter()
    for i,b in enumerate(branches):
        loc=b["source_reference"]; origin=loc["origin"]
        if origin not in ("result","terminal"):raise AssertionError("DOWNSTREAM_UNKNOWN_SOURCE_ORIGIN")
        raw=_get(result if origin=="result" else terminal,loc["path"])
        if _digest(raw)!=loc["source_record_sha256"]:raise AssertionError("DOWNSTREAM_BRANCH_SOURCE_RECORD_DRIFT")
        raw_dict=raw if isinstance(raw,dict) else {}
        bpath=["user_decision_delivery","branches",i]
        aids=[]
        for a in b.get("original_actions") or []:
            aid=a["action_id"]
            if aid not in actions:raise AssertionError("DOWNSTREAM_BRANCH_ACTION_OUTSIDE_ORIGINAL_ROOT")
            ai,act=actions[aid]
            if any(a.get(k)!=act.get(k) for k in ("case_id","actor_ids","occurred_at","source_record_digest","source_root","evidence_refs")):
                raise AssertionError("DOWNSTREAM_BRANCH_ACTION_SOURCE_OR_SUBJECT_DRIFT")
            bypath=_paths_for(b,aid)
            if bypath!=act.get("responsibility_exact_path_ids_by_domain"):
                raise AssertionError("DOWNSTREAM_BRANCH_ACTION_RESPONSIBILITY_PATH_DRIFT")
            if any(p not in paths or paths[p].get("event_id")!=aid for pp in bypath.values() for p in pp):
                raise AssertionError("DOWNSTREAM_BRANCH_PATH_OUTSIDE_EXACT_ACTION")
            if aid not in action_records:
                action_records[aid]=_governance_action(act,ai,result,locations,context_by_action,context_edges,profiles,duties,powers)
            aids.append(aid)
        mr=b.get("machine_context_evidence_refs") or {}
        hits=[locations.branch_hit(h) for h in _list(mr.get("exact_context_hits"))]
        docs=[]
        for ref in _list(mr.get("whole_source_refs")):
            did=ref.get("doc_id")
            if did in locations.src and locations.src[did]["source_root"]==ref.get("source_root"):
                locations.doc(did);docs.append(did)
        observations=_branch_observations(b,bpath,locations)
        trace=_trace_for(trace_index,loc)
        law=_law_basis(b,raw_dict,bpath,law_index,law_records)
        if b['branch_id'] in constitution_rows:
            ci,cr=constitution_rows[b['branch_id']]
            if cr['source_reference']!=loc:raise AssertionError('DOWNSTREAM_CONSTITUTIONAL_RAW_SOURCE_DRIFT')
            law['constitutional_reverse_ref']=_pointer(['constitutional_authority_reverse','branch_reverse_rows',ci],cr)
            law['constitutional_lookup_ids']=list(dict.fromkeys(q['lookup_id'] for q in cr['source_legal_lookup_refs']))
            law['constitutional_source_norm_names']=list(dict.fromkeys(q['title_zh'] for q in cr['source_legal_lookup_refs']))
            law['constitutional_source_names_or_pending_entry_not_applicability']=True
        drow=dynamic_rows.get(b["branch_id"])
        if drow:
            j,r=drow
            if r.get("source_reference")!=loc:raise AssertionError("DOWNSTREAM_DYNAMIC_BRANCH_SOURCE_DRIFT")
            actual_rows=[]
            for bound in r.get("typed_model_provider_bindings") or []:
                actual=runtime_rows.get((bound["model_id"],b["branch_id"]))
                if actual:
                    if any(actual.get(k)!=bound.get(k) for k in ("source_record_sha256","exact_binding_sha256","expanded_state_count","changed_transition_count","frontier_count","conditional_effect_transition_count","role_window_transition_count","trace_only_transition_count")):
                        raise AssertionError("DOWNSTREAM_BRANCH_ROUTE_INDEX_ACTUAL_CALCULATION_DRIFT")
                    actual_rows.append(actual)
                elif bound.get("expanded_state_count"):
                    raise AssertionError("DOWNSTREAM_BRANCH_RUNTIME_CALCULATION_MISSING")
            if r.get("projected_condition"):
                projection=r["projected_condition"]
                review=terminal["xiantian_dynamic_conduction"]["downstream_route_delivery_index"]["material_review"]
                for link in projection["links"]:
                    material_trace=review["traces"][link["trace_id"]]
                    operand=review["source_operands"][link["action_id"]]
                    if (material_trace["model_id"]!=operand["model_id"] or not material_trace["state_value_ids"]
                            or projection["source_record_sha256"]!=loc["source_record_sha256"]):
                        raise AssertionError("DOWNSTREAM_PROJECTED_SOURCE_DRIFT")
                    actual_rows.append({"model_id":material_trace["model_id"],"action_id":link["action_id"],
                        "binding_kind":projection["method"],"material_review_trace_id":link["trace_id"],
                        "expanded_state_count":len(material_trace["state_value_ids"]),
                        "role_window_transition_count":material_trace["changed_transition_count"]})
            dyn={"status":r.get("status"),"typed_model_provider_bindings":deepcopy(r.get("typed_model_provider_bindings") or []),
                 "actual_state_calculation_refs":actual_rows,
                 "projected_condition":deepcopy(r.get("projected_condition")),
                 "review_only_model_ids":deepcopy(r.get("review_only_model_ids") or []),
                 "unmapped_reason":deepcopy(r.get("unmapped_reason")),
                 "future_evidence_required":deepcopy(r.get("future_evidence_required") or []),
                 "route_index_ref":_pointer(["xiantian_dynamic_conduction","downstream_route_delivery_index","rows",j],r),
                 "dynamic_index_link_is_not_merits_or_legal_applicability":True}
        else:
            dyn={"status":"NO_TYPED_RUNTIME_ROUTE_INDEX_AVAILABLE_NOT_DYNAMICALLY_PROVED","typed_model_provider_bindings":[],
                 "actual_state_calculation_refs":[],"review_only_model_ids":[],"route_index_ref":None,"dynamic_index_link_is_not_merits_or_legal_applicability":True}
        row={"branch_id":b["branch_id"],"family":b["family"],"source_reference":deepcopy(loc),
             "source_context":deepcopy(b.get("source_context") or {}),
             "source_context_is_not_new_actor_assignment":True,
             "original_action_basis_ids":aids,
             "actual_runtime_provider_linkage":trace,"dynamic_route_linkage":dyn,
             "evidence_basis":{"original_action_basis_ids":aids,
                "record_reviews":[{"action_id":aid,"state":reviewed[aid]["state"],
                    "task_ids":reviewed[aid]["review_windows"]["option_ids"],
                    "rule_ids":[rid for rid,r in reviews["rules"].items() if any(v["action_id"]==aid for v in r["inputs"])]}
                    for aid in aids if aid in reviewed],"branch_related_document_ids":sorted(set(docs)),
                "branch_related_document_is_not_necessarily_action_or_actor_proof":True,
                "branch_exact_context_refs":hits,"unresolved_source_refs":deepcopy(mr.get("unresolved_source_refs") or []),
                "support_and_source_leads_ref":_pointer(bpath+["recorded_support_or_source_leads"],b.get("recorded_support_or_source_leads") or {}),
                "counterevidence_and_unverified_ref":_pointer(bpath+["recorded_counterevidence_or_unverified_conditions"],b.get("recorded_counterevidence_or_unverified_conditions") or {}),
                "conditions_and_statutory_gates_ref":_pointer(bpath+["conditions_and_statutory_gates"],b.get("conditions_and_statutory_gates") or {}),
                "effects_if_conditions_satisfied_ref":_pointer(bpath+["possible_effects_if_conditions_satisfied"],b.get("possible_effects_if_conditions_satisfied") or {}),
                "scope_of_original_context_not_limited_to_hit":True},
             "legal_basis":law,
             "real_world_and_governance_basis":{"original_action_basis_ids":aids,
                "specific_scope_observation_refs":observations,
                "dimension_statuses":_governance_dimensions(aids,action_records,observations,raw_dict,origin,loc["path"]),
                "provider_scoped_condition_or_cost_leads":[{**_ref(origin,loc["path"]+[k],raw_dict[k]),
                       "field":k,"status":"SOURCE_RECORD_CONDITION_TO_VERIFY_NOT_INDEPENDENT_REAL_WORLD_POWER"}
                       for k in SCOPED_REVIEW_FIELDS if raw_dict.get(k) not in (None,"",[],{})],
                "status":"ACTION_OR_SCOPE_REPORTS_AVAILABLE_NOT_ADJUDICATED" if aids or observations else "NO_EXACT_ACTION_OR_SCOPE_GOVERNANCE_EVIDENCE_BOUND",
                "unverified_conditions_ref":_pointer(bpath+["recorded_counterevidence_or_unverified_conditions"],b.get("recorded_counterevidence_or_unverified_conditions") or {}),
                "unproved_power_resources_constraints_organizational_relation_and_actual_effect_not_scored":True,
                "possible_effects_not_actual_power_or_merits":True},
             "user_decision":deepcopy(POLICY)}
        out.append(row)
        counts["with_original_action"]+=bool(aids)
        counts["with_reverified_exact_context"]+=any(h["status"]=="EXACT_CORPUS_POSITION_AND_ROLE_REVERIFIED" for h in hits)
        counts["with_related_source_documents"]+=bool(docs)
        counts["with_exact_runtime_output_prefix"]+=trace["status"]=="EXACT_RUNTIME_OUTPUT_PREFIX_LINKED"
        counts["with_linked_official_text"]+=law["status"]=="EXACT_BRANCH_LINKED_OFFICIAL_ARTICLE_TEXT_AVAILABLE_VERSION_PENDING"
        counts["with_law_candidates_or_locators"]+=bool(law["provider_law_candidate_refs"] or law["registered_element_law_refs"] or law["existing_verbatim_excerpt_refs"] or law["exact_official_article_request_refs"])
        counts["with_typed_dynamic_registration"]+=bool(dyn["typed_model_provider_bindings"] or dyn.get("projected_condition"))
        counts["with_actual_typed_dynamic_calculation"]+=bool(dyn["actual_state_calculation_refs"])
        counts["with_scope_observation"]+=bool(observations)
    if [r["branch_id"] for r in out]!=ids:raise AssertionError("DOWNSTREAM_BRANCH_BASIS_NOT_CONSERVED")
    basis={"contract_id":CONTRACT_ID,"policy":deepcopy(POLICY),"source_epoch_sha256":corpus["corpus_sha256"],
            "original_action_sha256":_digest(result["origin_master_action_ledger"]["actions"]),
            "original_responsibility_sha256":_digest(result["responsibility_ledger"]),
            "provider_trace_receipt_sha256":provider_trace.get("receipt_sha256") if isinstance(provider_trace,dict) else None,
            "original_branch_inventory_sha256":_digest([{"branch_id":b["branch_id"],"source_reference":b["source_reference"]} for b in branches]),
            "branch_basis":out,"original_action_basis_registry":action_records,
            "source_document_registry":locations.documents,"source_position_registry":locations.registry,
            "exact_official_article_request_registry":law_records,
            "coverage":{"original_branch_count":len(ids),"basis_branch_count":len(out),"all_original_branch_ids_conserved":True,
                        "basis_by_family":dict(sorted(Counter(b["family"] for b in branches).items())),
                        **dict(counts),"without_exact_runtime_output_prefix":len(ids)-counts["with_exact_runtime_output_prefix"],
                        "without_linked_official_text":len(ids)-counts["with_linked_official_text"],
                        "without_typed_dynamic_registration":len(ids)-counts["with_typed_dynamic_registration"],
                        "original_action_basis_count":len(action_records),"exact_position_registry_count":len(locations.registry),
                        "source_document_registry_count":len(locations.documents),
                        "no_full_national_law_coverage_no_real_world_strength_claim":True,
                        "unverified_branch_or_dynamic_dependency_not_removed":True}}

    import source_forensic_units, professional_skill_graph, skill_conduction
    forensic = basis["source_forensic_units"] = source_forensic_units.build(result, terminal)
    graph = basis["professional_skill_graph"] = professional_skill_graph.build(result, terminal, forensic)
    for branch in out:
        # Direct action bindings only. A material-only projection keeps its own
        # provenance and cannot silently borrow a nearby action or its tasks.
        branch["professional_dependency_refs"] = [
            aid for aid in branch["original_action_basis_ids"] if aid in graph["by_action"]]
        if branch["professional_dependency_refs"] != branch["original_action_basis_ids"]:
            raise AssertionError("PROFESSIONAL_BRANCH_ACTION_MISSING")
    basis["skill_conduction"] = skill_conduction.build(
        result, terminal, provider_trace, basis, trace_index=trace_index)
    return basis


def validate(result,terminal,provider_trace,actual=None):
    if actual is None:actual=terminal.get("downstream_branch_basis")
    from xiantian_conductor import _exact_replay
    import downstream_provider_trace as trace
    verified = {}
    trace.validate_receipt(provider_trace, terminal["machine_context_intake"]["corpus_sha256"],
                           result, terminal, final_output_hashes=verified)
    expected = _build(result, terminal, provider_trace, verified)
    if actual!=expected or any(not _exact_replay(actual[k],expected[k]) for k in
            ("skill_conduction", "professional_skill_graph", "source_forensic_units")):
        raise AssertionError("DOWNSTREAM_BRANCH_BASIS_CHANGED_MISSING_OR_USER_CHOICE_OVERRIDDEN")
    return True
