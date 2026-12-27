"""Scoped actual Python provider receipts, not an independent AI execution claim.

Only registered local source functions are observed. Inputs and outputs are
summarized as stable hashes, counts and exact delivery paths; raw arguments,
document text, secret values, and unrelated calls are not collected. The
caller starts after complete machine context and stops before final validation.
Internal validation/reconstruction calls are separately counted, not credited
as new provider work. Receipts do not authenticate underlying evidence.
"""
from collections import Counter
from functools import lru_cache
from types import CodeType
from user_decision_delivery import STRATEGY_FIELDS, DECISION_FIELDS, TRACE_ONLY
import ast
import hashlib
import json
from pathlib import Path
import sys
import re
import inspect

CONTRACT_ID="JWZ_DOWNSTREAM_ACTUAL_PROVIDER_TRACE_V1"
_ROOT=Path(__file__).resolve().parent

# Every registered function has a narrow, named role. A wrapper is not a
# substitute for an uninvoked specialist; nested functions have their own receipts.
FUNCTIONS={
 "continuity_conductor.py":("run_unified_case","conduct","_same_origin_procedure_lifecycle","_attach_procedural_effects"),
 "choice_chain_core.py":("run_unified_case","_participant_root","_duty_preconditions","_discover_connected_cases","_rights_origin",
   "_participant_action_demands","_sequence","_forward_norm_chains","_strategy","_master_origin_ledger","_responsibility_traction_network",
   "_fact_conditioned_right_relief","_criminal_charge_sentence_calibration","_objective_knowledge_conduction","_pdf_ordered_derivation"),
 "litigation_core.py":("run_unified_case","_public_power_audit","_records"),
 "procedural_foundation_audit.py":("normalize_case_family","audit","_system_foundation","_actor_behavior_network","_remedies"),
 "court_foundation_engine.py":("run_unified_case","audit_court_foundation","audit_substantive_procedural_rights"),
 "foreign_litigation.py":("run_unified_case","analyze","normalize_interregional_input"),
 "responsibility_contract.py":("run_unified_case","build_contract","_foreign"),
 "procedure_rules.py":("run_case","compile_procedural_fits"),
 "context_engine.py":("run_unified_case","analyze_research_packet","build_fact_time_graph","build_event_evidence_index","_retrieval_evidence_ledger",
   "rank_comparable_cases","rank_causal_consistent_cases","mine_case_associations"),
 "governance_linker.py":("build_parallel_review","_build_event_review","_legal_knowledge_review","classify_organization","_case_with_extracted_elements","extract_precise_elements"),
 "role_duty_engine.py":("audit",),
 "role_sanction_feedback.py":("attach",),
 "fact_temporal_context.py":("build",),
 "procedure_evidence_engine.py":("audit",),
 "authority_universe.py":("attach","_signed_norm_derivation","_official_article_conduction","_official_provider_case_conduction","_source_tree_research"),
 "constitutional_basis_graph.py":("build_terminal_reverse",),
 "docket_intake.py":("preflight","docket_map","bind_subject_profiles","terminal_navigation"),
 "dossier_archive_review.py":("review","bind","terminal"),
 "dossier_responsibility_review.py":("review","terminal"),
 "live_engine.py":("bind_shared_responsibility","conduct_zero_origin_and_new_claims","derive_source_right_and_norm_claims","build_additional_claimant_programs",
   "_dossier_reverse_gate","_continuing_attorney_source_review","_stage_and_duration_review","audit_evidence_to_terminal",
   "_terminal_procedural_leverage","build_claimant_terminal_delivery"),
 "procedural_genesis_conduction.py":("derive","attach"),
 "official_practice_signals.py":("build","attach"),
 "anomaly_parasitic_conduction.py":("derive","attach"),
 "user_decision_delivery.py":("build","structural_review_choices"),
 "xiantian_conductor.py":("build",),
}

# Exact final delivery paths of returned objects where the original caller
# assigns that object. Additional enclosing wrappers retain their own actual
# field-level output snapshots, not guessed ownership.
ALIASES={
 ("choice_chain_core.py","_participant_root"):("result",("all_participant_actor_root",)),
 ("choice_chain_core.py","_duty_preconditions"):("result",("early_role_duty_preconditions",)),
 ("choice_chain_core.py","_rights_origin"):("result",("rights_origin_first",)),
 ("choice_chain_core.py","_participant_action_demands"):("result",("strategy_six_questions","human_initiated_action_demands")),
 ("choice_chain_core.py","_forward_norm_chains"):("result",("automatic_norm_chains",)),
 ("choice_chain_core.py","_strategy"):("result",("strategy_six_questions","preissue_litigation_attack")),
 ("choice_chain_core.py","_master_origin_ledger"):("result",("origin_master_action_ledger",)),
 ("choice_chain_core.py","_responsibility_traction_network"):("result",("responsibility_neural_traction",)),
 ("choice_chain_core.py","_fact_conditioned_right_relief"):("result",("fact_conditioned_right_relief",)),
 ("choice_chain_core.py","_criminal_charge_sentence_calibration"):("result",("criminal_charge_sentencing_weight",)),
 ("choice_chain_core.py","_objective_knowledge_conduction"):("result",("objective_knowledge_and_intent_conduction",)),
 ("choice_chain_core.py","_pdf_ordered_derivation"):("result",("pdf_structural_derivation",)),
 ("litigation_core.py","_records"):("result",("procedural_rights_ledger",)),
 ("procedural_foundation_audit.py","audit"):("result",("independent_procedural_audit",)),
 ("role_duty_engine.py","audit"):("result",("role_duty_obligation_audit",)),
 ("fact_temporal_context.py","build"):("result",("real_world_fact_context_network",)),
 ("procedure_evidence_engine.py","audit"):("result",("procedure_evidence_conduction",)),
 ("authority_universe.py","attach"):("result",("legal_authority_universe",)),
 ("authority_universe.py","_source_tree_research"):("result",("law_source_tree_network",)),
 ("constitutional_basis_graph.py","build_terminal_reverse"):("terminal",("constitutional_authority_reverse",)),
 ("docket_intake.py","docket_map"):("result",("docket_procedure_intake",)),
 ("docket_intake.py","bind_subject_profiles"):("result",("docket_subject_review",)),
 ("docket_intake.py","terminal_navigation"):("terminal",("docket_navigation",)),
 ("dossier_archive_review.py","bind"):("result",("dossier_archive_review",)),
 ("dossier_archive_review.py","terminal"):("terminal",("dossier_archive_navigation",)),
 ("dossier_responsibility_review.py","review"):("result",("dossier_responsibility_review",)),
 ("dossier_responsibility_review.py","terminal"):("terminal",("dossier_responsibility_navigation",)),
 ("live_engine.py","build_additional_claimant_programs"):("result",("strategy_six_questions","additional_claimant_programs")),
 ("live_engine.py","bind_shared_responsibility"):("result",("release_convergence_contract",)),
 ("live_engine.py","conduct_zero_origin_and_new_claims"):("result",("zero_origin_legal_and_six_route_conduction",)),
 ("live_engine.py","derive_source_right_and_norm_claims"):("result",("dynamic_source_norm_right_derivation",)),
 ("live_engine.py","_dossier_reverse_gate"):("result",("full_dossier_reverse_coverage",)),
 ("live_engine.py","_continuing_attorney_source_review"):("result",("attorney_multi_case_duty_and_prohibition_review",)),
 ("live_engine.py","_stage_and_duration_review"):("result",("cross_stage_term_and_rights_review",)),
 ("live_engine.py","audit_evidence_to_terminal"):("result",("evidence_to_terminal_provenance_gate",)),
 ("live_engine.py","_terminal_procedural_leverage"):("terminal",("tier3_claimant_relief_and_structural_procedure","law_burden_and_authority_leverage")),
 ("user_decision_delivery.py","structural_review_choices"):("terminal",("tier3_claimant_relief_and_structural_procedure","structural_pressure_candidates")),
 ("procedural_genesis_conduction.py","derive"):("result",("procedural_genesis_and_fee_conduction",)),
 ("official_practice_signals.py","build"):("result",("official_practice_signals",)),
 ("anomaly_parasitic_conduction.py","derive"):("result",("anomaly_parasitic_conduction",)),
 ("user_decision_delivery.py","build"):("terminal",("user_decision_delivery",)),
 ("xiantian_conductor.py","build"):("terminal",("xiantian_dynamic_conduction",)),
}
# Mutating functions have explicit permitted output projections. Receipts also
# retain the pre-mutation hash and disclose unchanged fields.
MUTATIONS={
 ("procedural_genesis_conduction.py","attach"):{"terminal":[("procedural_genesis_and_fee_conduction",),("tier3_claimant_relief_and_structural_procedure","procedural_genesis_review_order")]},
 ("official_practice_signals.py","attach"):{"result":[("official_practice_signals",),("strategy_six_questions","official_practice_signal_atlas")],"terminal":[("official_practice_signal_atlas",),("tier3_claimant_relief_and_structural_procedure","official_practice_current_focus_routes")]},
 ("anomaly_parasitic_conduction.py","attach"):{"result":[("anomaly_parasitic_conduction",),("strategy_six_questions","anomaly_parasitic_conduction")],"terminal":[("anomaly_parasitic_conduction",),("tier3_claimant_relief_and_structural_procedure","anomaly_review_order"),("tier3_claimant_relief_and_structural_procedure","anomaly_cluster_review_order")]},
 ("authority_universe.py","attach"):{"result":[("legal_authority_universe",),("law_source_tree_network",),("official_source_provider_network",),("strategy_six_questions","legal_authority_actionable_programs"),("strategy_six_questions","law_source_tree_actionable_requests"),("strategy_six_questions","official_source_legal_research_requests")]},
 ("authority_universe.py","_official_article_conduction"):{"result":[("legal_authority_universe","official_article_resolution"),("strategy_six_questions","official_article_resolution"),("strategy_six_questions","legal_authority_actionable_programs")]},
 ("authority_universe.py","_official_provider_case_conduction"):{"result":[("official_source_provider_network",),("strategy_six_questions","official_source_legal_research_requests")]},
 ("continuity_conductor.py","_same_origin_procedure_lifecycle"):{"result":[("strategy_six_questions","same_transaction_procedural_rights_first"),("strategy_six_questions","unmapped_cross_case_procedure_sources")]},
 ("continuity_conductor.py","_attach_procedural_effects"):{"result":[("strategy_six_questions","claimant_offense_procedural_effects")]},
 ("role_sanction_feedback.py","attach"):{"result":[("role_sanction_feedback",),("strategy_six_questions","role_sanction_feedback")]},
}
WRAPPERS={(m,"run_unified_case") for m in FUNCTIONS if "run_unified_case" in FUNCTIONS[m]}|{("continuity_conductor.py","conduct"),("responsibility_contract.py","build_contract")}
CONTROLLER="case-issue-engine"
SKILLS={
 CONTROLLER:["user_decision_delivery.py:build","xiantian_conductor.py:build"],
 "case-evidence-model":["choice_chain_core.py:_participant_root","choice_chain_core.py:_master_origin_ledger","fact_temporal_context.py:build"],
 "context-fidelity-engine":["context_engine.py:analyze_research_packet","context_engine.py:_retrieval_evidence_ledger"],
 "court-foundation-audit":["procedural_foundation_audit.py:audit","court_foundation_engine.py:audit_court_foundation"],
 "criminal-evidence-inference":["choice_chain_core.py:_objective_knowledge_conduction","authority_universe.py:_signed_norm_derivation"],
 "criminal-issue-engine":["authority_universe.py:attach","choice_chain_core.py:_criminal_charge_sentence_calibration"],
 "criminal-judgment-audit":["procedural_foundation_audit.py:audit","choice_chain_core.py:_pdf_ordered_derivation","context_engine.py:analyze_research_packet"],
 "criminal-multiagent-arbiter":["choice_chain_core.py:_strategy","choice_chain_core.py:_responsibility_traction_network"],
 "interregional-litigation":["responsibility_contract.py:_foreign","foreign_litigation.py:analyze"],
 "legal-knowledge-evidence":["authority_universe.py:attach","context_engine.py:_retrieval_evidence_ledger","authority_universe.py:_official_article_conduction"],
 "parallel-governance-linker":["governance_linker.py:build_parallel_review","role_duty_engine.py:audit","role_sanction_feedback.py:attach"],
 "precision-case-elements":["governance_linker.py:extract_precise_elements","governance_linker.py:_case_with_extracted_elements","choice_chain_core.py:_sequence","procedure_evidence_engine.py:audit"],
}
# The court layer contains the original research and governance controller.
# Local aliases intentionally stay out of _PUBLIC_ROOTS: a wrapper around the
# entire nested graph is not an extra specialist receipt.
_ORIGINAL=("original_case_engine","original_case_engine")
NESTED_RETURNS={
 ("context_engine.py","_retrieval_evidence_ledger"):_ORIGINAL+("research","research_audit_adjudication"),
 ("court_foundation_engine.py","audit_court_foundation"):("original_case_engine","independent_court_foundation_audit"),
 ("governance_linker.py","build_parallel_review"):_ORIGINAL+("core",),
 ("governance_linker.py","extract_precise_elements"):_ORIGINAL+("core","precision_elements"),
 ("authority_universe.py","_signed_norm_derivation"):("legal_authority_universe","signed_origin_derivation"),
 ("responsibility_contract.py","_foreign"):("foreign_litigation",),
 ("foreign_litigation.py","analyze"):("foreign_litigation",),
}
# Capture the actual columns *at return*, before later providers enrich rows.
# Partial projections may never stand in for a full branch output prefix.
SKILL_COLUMNS={
 ("choice_chain_core.py","_master_origin_ledger"):(("origin_master_action_ledger","actions"),
   ("action_id","actor_ids","case_id","occurred_at","source_root","source_record_digest","evidence_refs","responsibility_exact_path_ids_by_domain")),
 ("choice_chain_core.py","_sequence"):(("preissue_choice_conduction","nodes"),
   ("source_human_action_id","source_record_digest","canonical_actor_id","occurred_at","case_id","source_root")),
 ("procedure_evidence_engine.py","audit"):(("procedure_evidence_conduction","routes"),
   ("action_id","actor_id","case_id","source_root","evidence_route_id","procedure","case_specific_burden_subject_pending")),
 ("role_duty_engine.py","audit"):(("role_duty_obligation_audit","duty_ledger"),
   ("operator_id","actor_id","actual_event_ids","duty_legal_status","duty_is_established")),
 ("role_sanction_feedback.py","attach"):(("role_sanction_feedback","actions"),
   ("action_id","case_id","source_root","occurred_at","exact_liability_paths_by_domain","sanction_review_ids","actual_operator_unknown_and_sanctions_not_attributed")),
}
def column_projection(key,rows):
    path,fields=SKILL_COLUMNS[key]
    selected=[{f:r[f] for f in fields if f in r} for r in rows]
    return {"origin":"result","path":list(path),"columns":list(fields),**_summary(selected)}

def _capabilities(calls):
    mapped={}
    for name,ids in SKILLS.items():
        pids=[_identity(*x.split(":")) for x in ids]
        mapped[name]={"registered_function_ids":pids,
                      "actual_function_call_ids":[c["call_id"] for c in calls if c["provider_id"] in pids],
                      "not_an_independent_ai_execution":True}
    return mapped
from canonical_json_stream import fingerprint as _canonical_fingerprint

def _sha(b):return hashlib.sha256(b).hexdigest()
def _json_default(v):
    if isinstance(v,(set,frozenset)):return sorted(v,key=str)
    if isinstance(v,Path):return str(v)
    # No repr of opaque objects; it can contain addresses or private values.
    return {"opaque_type":type(v).__name__}
def _digest(v):
    try:return _canonical_fingerprint(v,default=_json_default)[0]
    except TypeError:
        # Internal tuple/mixed-type maps are not JSON delivery paths. Keep a
        # type-tagged deterministic digest without retaining their contents.
        def clean(x):
            if isinstance(x,dict):return {"__typed_map__":sorted([[type(k).__name__,str(k),clean(y)] for k,y in x.items()],key=lambda row:(row[0],row[1]))}
            if isinstance(x,(list,tuple)):return [clean(y) for y in x]
            if isinstance(x,(set,frozenset)):return sorted([clean(y) for y in x],key=lambda y:json.dumps(y,ensure_ascii=False,sort_keys=True,default=_json_default))
            return x
        return _canonical_fingerprint(clean(v),default=_json_default)[0]
def _summary(v):return {"sha256":_digest(v),"count":len(v) if isinstance(v,(list,tuple,dict,set)) else None,"type":type(v).__name__}
_MISSING=object()
def _get(v,path):
    for k in path:
        if isinstance(v,dict) and k in v:v=v[k]
        elif isinstance(v,(list,tuple)) and type(k) is int and 0<=k<len(v):v=v[k]
        else:return _MISSING
    return v
def _identity(module,name):
    return "scripts/"+module+":"+name
@lru_cache(maxsize=64)
def _file_fingerprints(module,raw):
    text=raw.decode("utf-8");tree=ast.parse(text);lines=raw.splitlines(keepends=True)
    file_sha=_sha(raw)
    compiled=compile(text,module,"exec",dont_inherit=True,optimize=sys.flags.optimize)
    code_map={x.co_name:x for x in compiled.co_consts if isinstance(x,CodeType)}
    return {node.name:{"source_file_sha256":file_sha,"function_source_sha256":_sha(b"".join(lines[node.lineno-1:node.end_lineno])),
             "source_line_start":node.lineno,"source_line_end":node.end_lineno,
             "execution_bytecode_sha256":_sha(code_map[node.name].co_code)}
            for node in tree.body if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)) and node.name in FUNCTIONS[module]}
def _fingerprints():
    result={}
    for module,names in FUNCTIONS.items():
        local=_file_fingerprints(module,(_ROOT/module).read_bytes())
        for n in names:
            if n not in local:raise AssertionError("TRACE_WHITELIST_FUNCTION_MISSING:"+module)
            result[(module,n)]=local[n]
    return result
def _source_input(k,v):
    # Source-conserved identity projections avoid re-serializing copies of
    # every full document and full responsibility graph at each nested call.
    if k=="documents" and isinstance(v,list):
        rows=[]
        for d in v:
            if not isinstance(d,dict):continue
            mm=d.get("_machine_context_source") or {}
            fields=[(f.get("field_id"),f.get("content_sha256")) for f in mm.get("machine_fields",[])]
            if not fields and isinstance(d.get("body"),str):fields=[("body",_sha(d["body"].encode()))]
            rows.append({"doc_id":d.get("doc_id"),"source_root":d.get("source_root") or d.get("doc_id"),"field_sha256":fields})
        return {**_summary(rows),"projection":"SUPPLIED_SOURCE_OCCURRENCE_AND_TEXT_HASH","source_ids":[r["doc_id"] for r in rows]}
    if k=="machine_context_intake" and isinstance(v,dict):
        return {**_summary(v.get("corpus_sha256")),"projection":"EXACT_MACHINE_CORPUS_LOCK"}
    if k in ("actions","origin_master_action_ledger","all_participant_actor_root"):
        rows=v if isinstance(v,list) else v.get("actions",[]) if isinstance(v,dict) else []
        if rows and all(isinstance(a,dict) and a.get("action_id") for a in rows):
            projected=[{f:a.get(f) for f in ("action_id","source_record_digest","source_root","occurred_at","evidence_refs")} for a in rows]
            return {**_summary(projected),"projection":"ORIGINAL_ACTION_SOURCE_IDENTITY_AND_DATE"}
    if k=="responsibility_ledger" and isinstance(v,list) and all(isinstance(a,dict) for a in v):
        return {**_summary([{f:a.get(f) for f in ("path_id","event_id","domain","source_root")} for a in v]),"projection":"EXISTING_RESPONSIBILITY_PATH_IDENTITY"}
    return _summary(v)

def _input(value):
    if isinstance(value,dict):
        common=("documents","events","actors","legal_sources","case_family","origin_master_action_ledger","responsibility_ledger","all_participant_actor_root",
                "legal_authority_universe","docket_procedure_intake","dossier_responsibility_review","machine_context_intake","actions","branches",
                "procedure_evidence_conduction","source_registry","rights_origin_first")
        fields={k:_source_input(k,value[k]) for k in common if k in value}
        docs=value.get("documents")
        if isinstance(docs,list):
            fields["supplied_document_source_ids"]=[{"doc_id":d.get("doc_id"),"source_root":d.get("source_root") or d.get("doc_id")} for d in docs if isinstance(d,dict) and d.get("doc_id")]
        return {"type":"dict","field_count":len(value),"projected_fields":fields} if fields else _summary(value)
    if isinstance(value,(list,tuple,str,int,bool,type(None),set,float)):return _summary(value)
    return {"type":type(value).__name__,"opaque_not_collected":True}
def _row(origin,path,value,method,**extra):
    return {"origin":origin,"path":list(path),**_summary(value),"method":method,**extra}
# These are the registered public decision source paths, plus explicit
# source-root and intermediate provider envelopes. Do not copy or hash every
# duplicate trace-only graph at every return layer.
_PUBLIC_ROOTS={p[0] for _,p in ALIASES.values()}|{"responsibility_ledger","core","research","foreign_litigation",
    "event_chronology","shared_fact_network","procedural_rights_ledger"}
_NESTED_STRATEGY={"objective_knowledge_and_intent_conduction","role_sanction_feedback","dynamic_actor_case_discovery",
    "attorney_multi_case_duty_and_prohibition_review","official_article_resolution","case_family_and_foundation_first",
    "unnecessary_routes","opposition_and_rebuttal","real_world_fact_context_network"}
def _wrapper_projection(value,origin):
    if not isinstance(value,dict):return []
    rows=[]
    for k,v in sorted(value.items()):
        if k=="strategy_six_questions" and isinstance(v,dict):
            for name,val in sorted(v.items()):
                decision_list=(name not in TRACE_ONLY and isinstance(val,list) and
                    any(isinstance(r,dict) and DECISION_FIELDS.intersection(r) for r in val))
                if name in STRATEGY_FIELDS or name in _NESTED_STRATEGY or decision_list:
                    if name=="real_world_fact_context_network" and isinstance(val,dict):
                        rows.extend(_row(origin,(k,name,f),x,"RETURNED_FIELD") for f,x in sorted(val.items()) if f.endswith("_inquiries"))
                    else:rows.append(_row(origin,(k,name),val,"RETURNED_FIELD"))
        elif k in _PUBLIC_ROOTS:
            rows.append(_row(origin,(k,),v,"RETURNED_FIELD"))
    if not rows:return [_row("return_local",(),value,"RETURNED_OBJECT_NO_FINAL_PATH_ASSERTED")]
    return rows

class ProviderTrace:
    def __init__(self,corpus_sha256=None):
        self.corpus_sha256=None;self.fingerprints=_fingerprints();self.calls=[]
        self.active={};self.rechecks=Counter();self.ordinal=0;self.previous=None;self.finished=False
        self.suspend_frame=None;self.code_keys={};self.trace_mode=False;self.previous_trace=None;self.monitor_id=None;self.monitor_events=0
        if corpus_sha256 is not None:self.activate(corpus_sha256)
    def activate(self,corpus_sha256):
        if self.corpus_sha256 is not None or not isinstance(corpus_sha256,str) or not re.fullmatch(r"[a-f0-9]{64}",corpus_sha256):
            raise ValueError("TRACE_CORPUS_REQUIRED_OR_ALREADY_ACTIVE")
        self.corpus_sha256=corpus_sha256
    def __enter__(self):
        if self.finished or self.active:raise AssertionError("TRACE_CONTEXT_ALREADY_USED")
        monitoring=getattr(sys,"monitoring",None)
        if monitoring is not None:
            self.monitor_id=next((i for i in (3,4) if monitoring.get_tool(i) is None),None)
            if self.monitor_id is not None:
                monitoring.use_tool_id(self.monitor_id,"jwz-downstream-receipt")
                e=monitoring.events
                monitoring.register_callback(self.monitor_id,e.PY_START,self._monitor_start)
                monitoring.register_callback(self.monitor_id,e.PY_RETURN,self._monitor_return)
                monitoring.register_callback(self.monitor_id,e.PY_UNWIND,self._monitor_unwind)
                self.monitor_events=e.PY_START|e.PY_RETURN|e.PY_UNWIND
                monitoring.set_events(self.monitor_id,self.monitor_events)
                return self
        self.previous_trace=sys.gettrace()
        # The call-only trace avoids unrelated line/return/C events. An existing
        # debugger/trace is preserved by using the independent profile fallback.
        self.trace_mode=self.previous_trace is None
        if self.trace_mode:sys.settrace(self._trace)
        else:
            self.previous=sys.getprofile()
            if self.previous is not None and not callable(self.previous):raise RuntimeError("TRACE_ACTIVE_NONCALLABLE_PROFILE")
            sys.setprofile(self._profile)
        return self
    def __exit__(self,kind,value,tb):
        if self.monitor_id is not None:
            monitoring=sys.monitoring;monitoring.set_events(self.monitor_id,0)
            for event in (monitoring.events.PY_START,monitoring.events.PY_RETURN,monitoring.events.PY_UNWIND):
                monitoring.register_callback(self.monitor_id,event,None)
            monitoring.free_tool_id(self.monitor_id);self.monitor_id=None
        elif self.trace_mode:sys.settrace(self.previous_trace)
        else:sys.setprofile(self.previous)
        self.finished=True
        if kind is None and self.active:raise AssertionError("TRACE_UNBALANCED_PROVIDER_CALLS")
        return False
    def _key(self,frame):
        code=frame.f_code
        if code in self.code_keys:return self.code_keys[code]
        filename=code.co_filename;module=filename.rsplit("/",1)[-1];name=code.co_name
        key=(module,name) if (module,name) in self.fingerprints and Path(filename).resolve().parent==_ROOT else None
        self.code_keys[code]=key
        return key
    def _verification_ancestor(self,frame):
        p=frame.f_back
        while p:
            name=p.f_code.co_name
            if (name.startswith(("verify","_verify","validate","_validate","reverse_verify")) and
                    Path(p.f_code.co_filename).resolve().parent==_ROOT):return True
            p=p.f_back
        return False
    def _monitor_start(self,code,instruction_offset):
        frame=sys._getframe(1)
        if self._key(frame) is None:return sys.monitoring.DISABLE
        if self.corpus_sha256 is not None:self._profile(frame,"call",None)
    def _monitor_return(self,code,instruction_offset,value):
        frame=sys._getframe(1)
        if self._key(frame) is None:return sys.monitoring.DISABLE
        if id(frame) in self.active:self._profile(frame,"return",value)
    def _monitor_unwind(self,code,instruction_offset,exception):
        frame=sys._getframe(1)
        if id(frame) in self.active:self._profile(frame,"return",None)
    def _trace(self,frame,event,arg):
        if self.corpus_sha256 is None:return None
        if event=="call":
            if self._key(frame) is None:return None
            self._profile(frame,event,arg)
            if id(frame) not in self.active:return None
            frame.f_trace_lines=False;frame.f_trace_opcodes=False
            return self._trace
        if event=="return":self._profile(frame,event,arg)
        return self._trace
    def _profile(self,frame,event,arg):
        if self.previous is not None:self.previous(frame,event,arg)
        if self.corpus_sha256 is None or event not in ("call","return"):return
        if self.suspend_frame is not None:
            if event!="return" or id(frame)!=self.suspend_frame:return
            self.suspend_frame=None
        key=self._key(frame)
        if key is None:return
        if event=="call":
            pid=_identity(*key)
            if _sha(frame.f_code.co_code)!=self.fingerprints[key]["execution_bytecode_sha256"]:raise AssertionError("TRACE_RUNTIME_CODE_SOURCE_DRIFT:"+pid)
            if self._verification_ancestor(frame):
                self.rechecks[pid]+=1;return
            parent=frame.f_back
            while parent is not None and id(parent) not in self.active:parent=parent.f_back
            call_id="CALL-"+str(len(self.calls)+1)
            names=frame.f_code.co_varnames[:frame.f_code.co_argcount+frame.f_code.co_kwonlyargcount]
            args=frame.f_locals
            mutation_before={}
            for origin,paths in MUTATIONS.get(key,{}).items():
                for path in paths:
                    val=_get(args.get(origin),path)
                    mutation_before[(origin,path)]=None if val is _MISSING else _digest(val)
            row={"call_id":call_id,"provider_id":pid,
                 "parent_call_id":self.active[id(parent)][0]["call_id"] if parent is not None else None,
                 "entry_order":self.ordinal,**self.fingerprints[key],
                 "input_summary":{n:_input(args[n]) for n in names if n in args},
                 "outputs":[]}
            self.ordinal+=1;self.calls.append(row);self.active[id(frame)]=(row,mutation_before)
            if key==("xiantian_conductor.py","build"):self.suspend_frame=id(frame)
        elif id(frame) in self.active:
            row,mutation_before=self.active.pop(id(frame));row["exit_order"]=self.ordinal;self.ordinal+=1
            row["return_type"]=type(arg).__name__;row["returned_none_or_exception_unresolved"]=arg is None
            if key in WRAPPERS:row["outputs"].extend(_wrapper_projection(arg,"result"))
            elif key==("docket_intake.py","preflight") and isinstance(arg,dict):
                if "docket_procedure_intake" in arg:row["outputs"].append(_row("result",("docket_procedure_intake",),arg["docket_procedure_intake"],"RETURNED_FIELD"))
                if "subject_source_intake" in arg:row["outputs"].append(_row("return_local",("subject_source_intake",),arg["subject_source_intake"],"RETURNED_FIELD"))
            elif key==("live_engine.py","build_claimant_terminal_delivery"):
                if isinstance(arg,dict):
                    for k,v in sorted(arg.items()):
                        if k=="tier3_claimant_relief_and_structural_procedure" and isinstance(v,dict):
                            row["outputs"].extend(_row("terminal",(k,f),x,"RETURNED_FIELD") for f,x in sorted(v.items()))
                        else:row["outputs"].append(_row("terminal",(k,),v,"RETURNED_FIELD"))
            elif key in NESTED_RETURNS and arg is not None:
                row["outputs"].append(_row("result",NESTED_RETURNS[key],arg,"RETURNED_OBJECT"))
            elif key==("governance_linker.py","_case_with_extracted_elements") and isinstance(arg,tuple) and arg[1] is not None:
                row["outputs"].append(_row("result",_ORIGINAL+("core","precision_elements"),arg[1],"RETURNED_TUPLE_ITEM_1"))
            elif key==("context_engine.py","analyze_research_packet") and isinstance(arg,dict):
                # query_plan is an internal dataclass. Its representation is
                # not a portable identity for the returned research packet.
                for field in ("locked_goal","event_evidence_index","case_original_documents","reverse_decision_traces"):
                    if field in arg:
                        row["outputs"].append(_row("result",_ORIGINAL+("research",field),arg[field],"RETURNED_FIELD"))
            elif key in ALIASES and arg is not None:
                origin,path=ALIASES[key];row["outputs"].append(_row(origin,path,arg,"RETURNED_OBJECT"))
            elif arg is not None:row["outputs"].append(_row("return_local",(),arg,"RETURNED_OBJECT_NO_FINAL_PATH_ASSERTED"))
            if key in SKILL_COLUMNS and isinstance(arg,dict):
                records=arg.get(SKILL_COLUMNS[key][0][-1])
                if isinstance(records,list):
                    row["skill_return_columns"]=column_projection(key,records)
            for (origin,path),before in mutation_before.items():
                v=_get(frame.f_locals.get(origin),path)
                if v is not _MISSING:
                    row["outputs"].append(_row(origin,path,v,"OBSERVED_MUTATED_ARGUMENT_FIELD",
                                               before_sha256=before,changed_from_entry=before!=_digest(v)))
    def call_unprofiled(self,fn,*args,**kwargs):
        """Actual explicit single dynamic-builder invocation, existing inner typed receipts own its fine calculations."""
        key=("xiantian_conductor.py","build")
        code=getattr(fn,"__code__",None)
        if (self.finished or self.corpus_sha256 is None or self.active or code is None or
            Path(code.co_filename).resolve()!=_ROOT/key[0] or code.co_name!=key[1] or
            _sha(code.co_code)!=self.fingerprints[key]["execution_bytecode_sha256"]):
            raise AssertionError("TRACE_UNPROFILED_CALL_NOT_REGISTERED_DYNAMIC_BUILDER")
        bound=inspect.signature(fn).bind(*args,**kwargs)
        row={"call_id":"CALL-"+str(len(self.calls)+1),"provider_id":_identity(*key),"parent_call_id":None,
             "entry_order":self.ordinal,**self.fingerprints[key],"input_summary":{k:_input(v) for k,v in bound.arguments.items()},
             "outputs":[],"explicit_actual_call_with_existing_inner_receipts":True}
        self.ordinal+=1;self.calls.append(row)
        if self.monitor_id is not None:
            current=self.monitor_events;sys.monitoring.set_events(self.monitor_id,0)
        elif self.trace_mode:
            current=sys.gettrace();sys.settrace(self.previous_trace)
        else:
            current=sys.getprofile();sys.setprofile(self.previous)
        try:
            value=fn(*args,**kwargs)
        finally:
            if self.monitor_id is not None:sys.monitoring.set_events(self.monitor_id,current)
            elif self.trace_mode:sys.settrace(current)
            else:sys.setprofile(current)
        row["exit_order"]=self.ordinal;self.ordinal+=1
        row["return_type"]=type(value).__name__;row["returned_none_or_exception_unresolved"]=value is None
        row["outputs"].append(_row("terminal",("xiantian_dynamic_conduction",),value,"RETURNED_OBJECT"))
        return value
    def receipt(self):
        if not self.finished or self.corpus_sha256 is None:raise AssertionError("TRACE_MUST_EXIT_BEFORE_RECEIPT")
        if self.active:raise AssertionError("TRACE_UNBALANCED_PROVIDER_CALLS")
        called={x["provider_id"] for x in self.calls}
        not_invoked=sorted({_identity(*k) for k in self.fingerprints}-called)
        skills=_capabilities(self.calls)
        controller=skills.pop(CONTROLLER)
        ret={"contract_id":CONTRACT_ID,"corpus_sha256":self.corpus_sha256,"calls":self.calls,"not_invoked":not_invoked,
             "controller_capability_mapping":{CONTROLLER:controller},
             "validation_recomputation_counts":dict(sorted(self.rechecks.items())),"expert_capability_mapping":skills,
             "machine_gate_opened_before_trace_activation":True,"dynamic_internal_calls_excluded_from_duplicate_capture":True,"no_raw_source_text_or_inferred_legal_fact_collected":True,
             "provider_receipt_does_not_prove_legal_conclusion":True,"decision_owner":"USER"}
        ret["receipt_sha256"]=_digest(ret);return ret

def validate_receipt(receipt,corpus_sha256,result=None,terminal=None,*,final_output_hashes=None):
    if isinstance(corpus_sha256,dict):corpus_sha256=corpus_sha256["corpus_sha256"]
    if receipt["contract_id"]!=CONTRACT_ID or receipt["corpus_sha256"]!=corpus_sha256 or receipt["receipt_sha256"]!=_digest({k:v for k,v in receipt.items() if k!="receipt_sha256"}):
        raise AssertionError("DOWNSTREAM_TRACE_RECEIPT_OR_CORPUS_DRIFT")
    fingerprints={_identity(*k):v for k,v in _fingerprints().items()}
    calls=receipt["calls"];seen={};orders=set()
    expected=_capabilities(calls)
    controller=expected.pop(CONTROLLER)
    if receipt.get("expert_capability_mapping")!=expected or receipt.get("controller_capability_mapping")!={CONTROLLER:controller}:
        raise AssertionError("DOWNSTREAM_SKILL_MAPPING_DRIFT")
    for i,r in enumerate(calls,1):
        pid=r["provider_id"];cid=r["call_id"];ent=r["entry_order"];ext=r["exit_order"];parent=r["parent_call_id"]
        if pid not in fingerprints or any(r[k]!=v for k,v in fingerprints[pid].items()) or cid!="CALL-"+str(i) or ent>=ext or ent in orders or ext in orders:
            raise AssertionError("DOWNSTREAM_TRACE_CALL_ID_SOURCE_OR_ORDER_DRIFT")
        if parent is not None and (parent not in seen or not seen[parent]["entry_order"]<ent<ext<seen[parent]["exit_order"]):
            raise AssertionError("DOWNSTREAM_TRACE_PARENT_DRIFT")
        orders.update((ent,ext));seen[cid]=r
    if orders!=set(range(2*len(calls))) or sorted(set(fingerprints)-{r["provider_id"] for r in calls})!=receipt["not_invoked"]:
        raise AssertionError("DOWNSTREAM_TRACE_CALL_CONSERVATION")
    mandatory={(m,n) for m,n in (
      ("docket_intake.py","preflight"),("docket_intake.py","bind_subject_profiles"),
      ("dossier_archive_review.py","review"),("dossier_archive_review.py","bind"),
      ("dossier_responsibility_review.py","review"),("continuity_conductor.py","run_unified_case"),
      ("choice_chain_core.py","run_unified_case"),("live_engine.py","bind_shared_responsibility"),
      ("live_engine.py","conduct_zero_origin_and_new_claims"),("live_engine.py","derive_source_right_and_norm_claims"),("live_engine.py","build_additional_claimant_programs"),
      ("procedural_genesis_conduction.py","derive"),("live_engine.py","build_claimant_terminal_delivery"),
      ("docket_intake.py","terminal_navigation"),("dossier_archive_review.py","terminal"),
      ("dossier_responsibility_review.py","terminal"),("procedural_genesis_conduction.py","attach"),
      ("official_practice_signals.py","attach"),("anomaly_parasitic_conduction.py","attach"),
      ("user_decision_delivery.py","build"),("constitutional_basis_graph.py","build_terminal_reverse"),("authority_universe.py","_source_tree_research"),("xiantian_conductor.py","build"))}
    if result is not None and not {_identity(*k) for k in mandatory}<={r["provider_id"] for r in calls}:
        raise AssertionError("DOWNSTREAM_TRACE_MANDATORY_CALL_MISSING")
    out={"call_count":len(calls),"exact_output_matches":[],"changed_or_absent_output_paths":[],"not_runtime_proof_replayed_from_final_output":True}
    if result is not None or terminal is not None:
        final_hashes={}
        for r in calls:
            for x in r["outputs"]:
                root={"result":result,"terminal":terminal}.get(x["origin"])
                if root is None:continue
                location=(x["origin"],tuple(x["path"]))
                if location not in final_hashes:
                    v=_get(root,x["path"])
                    final_hashes[location]=None if v is _MISSING else _digest(v)
                ref={"call_id":r["call_id"],"provider_id":r["provider_id"],"origin":x["origin"],"path":x["path"],"receipt_sha256":x["sha256"]}
                if final_hashes[location]==x["sha256"]:out["exact_output_matches"].append(ref)
                else:out["changed_or_absent_output_paths"].append(ref)
    if result is not None and terminal is not None:
        exact={(x["provider_id"],x["origin"],tuple(x["path"])) for x in out["exact_output_matches"]}
        required_outputs=[("docket_intake.py","preflight","result",("docket_procedure_intake",)),
                          ("dossier_archive_review.py","bind","result",("dossier_archive_review",)),
                          ("dossier_responsibility_review.py","review","result",("dossier_responsibility_review",)),
                          ("live_engine.py","conduct_zero_origin_and_new_claims","result",("zero_origin_legal_and_six_route_conduction",)),
                          ("live_engine.py","derive_source_right_and_norm_claims","result",("dynamic_source_norm_right_derivation",)),
                          ("live_engine.py","build_additional_claimant_programs","result",("strategy_six_questions","additional_claimant_programs")),
                          ("user_decision_delivery.py","build","terminal",("user_decision_delivery",)),
                          ("constitutional_basis_graph.py","build_terminal_reverse","terminal",("constitutional_authority_reverse",)),
                          ("authority_universe.py","_source_tree_research","result",("law_source_tree_network",)),
                          ("xiantian_conductor.py","build","terminal",("xiantian_dynamic_conduction",))]
        if not {(_identity(m,n),origin,path) for m,n,origin,path in required_outputs}<=exact:
            raise AssertionError("DOWNSTREAM_TRACE_MANDATORY_EXACT_OUTPUT_MISSING")
        # Output only. Never trust cached hashes from a caller, even for the
        # same object identity. Share this pass with the immediately following
        # branch reconstruction, after all mandatory call checks succeeded.
        if final_output_hashes is not None:
            final_output_hashes.clear()
            final_output_hashes.update(final_hashes)
    return out
