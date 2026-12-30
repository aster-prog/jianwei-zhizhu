"""Strict Xiantian recursive conditional state conductor.

Source material and existing legal projections are immutable.  A simulated
transition never writes a case, inserts an original act, or asserts a legal
finding.  The closed set of released provider adapters supplies the typed
conditions and actions; this module supplies dependency scheduling, not law.
"""
from __future__ import annotations

from collections import deque
from copy import deepcopy
from hashlib import sha256
import json
from math import prod
from canonical_json_stream import fingerprint as _canonical_fingerprint
import xiantian_dependency_weights as _WEIGHTS
import xiantian_lifecycle as _LIFECYCLE
import xiantian_composition as _COMPOSITION
import xiantian_route_geometry as _ROUTES
import xiantian_route_balance as _ROUTE_BALANCE
import xiantian_downstream_routes as _DOWNSTREAM_ROUTES
import xiantian_branch_operands as _OPERANDS
import xiantian_evidence_feedback as _EVIDENCE_FEEDBACK
import xiantian_proposition_review as _REVIEW
import actor_perspective as _PERSPECTIVE

CONTRACT_ID = "JWZ_XIANTIAN_DYNAMIC_V1"
POLICY = {
    "decision_owner": "USER", "selected_branch_id": None, "user_judgment": None,
    "no_model_selection_ranking_or_probability": True,
    "all_transitions_are_hypothetical": True, "strict_xiantian_only": True,
    "no_external_action_or_legal_finding": True,
    "source_evidence_and_statutory_thresholds_not_changed": True,
    "state_order_is_not_path_preference": True,
    "no_sensitive_attribute_strength_or_influence_score": True,
    "no_assumed_zero_sum": True,
}
# Deliberately finite. Every unexpanded state/action has an explicit frontier.
BUDGET = {"initial_states_per_model": 8, "states_per_model": 48,
          "transitions_per_model": 120, "action_depth": 5, "dynamic_models": 12}
# Static provider execution order is part of the public contract; dependencies
# are the previously completed calls, not an invented legal hierarchy.
SCHEDULE = (
    ("canonical_continuity", ()),
    ("docket_subject_binding", ("canonical_continuity",)),
    ("archive_binding", ("canonical_continuity",)),
    ("dossier_responsibility", ("archive_binding", "canonical_continuity")),
    ("shared_responsibility", ("canonical_continuity",)),
    ("zero_origin_claims", ("shared_responsibility",)),
    ("dynamic_source_norm_rights", ("shared_responsibility",)),
    ("procedural_genesis", ("canonical_continuity", "zero_origin_claims", "dynamic_source_norm_rights")),
    ("claimant_terminal", ("docket_subject_binding", "dossier_responsibility", "procedural_genesis")),
    ("global_user_branches", ("claimant_terminal",)),
)
DOMAINS = ("PERSONAL_CRIMINAL", "UNIT_CIVIL", "ORGANIZATIONAL")


def encoded(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), default=str).encode("utf-8")


def digest(value):
    return _canonical_fingerprint(value)[0]


def generation():
    # Bottom/earlier bit is preserved; new top bit grows in Yang then Yin order.
    rows = []
    parent = [0]
    for n in range(1, 8):
        next_level = [child for v in parent for child in _ROUTES.children(v, n-1)]
        assert len(next_level) == len(set(next_level)) == 1 << n
        rows.append({"depth": n, "capacity": 1 << n, "order": next_level,
                     "parent_projection": "s mod 2^(n-1)",
                     "classification": {1: "两仪", 2: "四象", 3: "八卦", 6: "六维／六十四"}
                         .get(n, "现代递归倍增扩展")})
        parent = next_level
    assert rows[2]["order"] == [7, 3, 5, 1, 6, 2, 4, 0]
    return {"structure": "XIANTIAN_RECURSIVE_BINARY_ONLY",
            "source_basis": "周易本义所述先天生长及乾兑离震巽坎艮坤次序；现代扩展不是古籍卦名",
            "no_houtian_orientation_or_interpretation": True, "levels": rows,
            "trigram_order": ["乾", "兑", "离", "震", "巽", "坎", "艮", "坤"],
            "append_rule": "s_new = s + b*2^n; b=1 then 0",
            "change_rule": "s_new = s XOR mask", "unbounded_dimension_schema": True,
            "all_states_do_not_mean_all_real_transitions_are_legal": True}


def _root_projection(result):
    master = result["origin_master_action_ledger"]
    return {"action_ids": [x["action_id"] for x in master["actions"]],
            "actor_ids": [x["actor_id"] for x in result["all_participant_actor_root"]["participants"]],
            "path_ids": master["shared_liability_path_ids"]}


def _branch_projection(decision):
    return [{"branch_id": x["branch_id"], "source_reference": x["source_reference"]}
            for x in decision["branches"]]


def _terminal_projection(terminal):
    return {"full_zero_root_action_ids": terminal["full_zero_root_action_ids"],
            "full_zero_root_actor_ids": terminal["full_zero_root_actor_ids"],
            "all_source_hypotheses_count": terminal["all_source_hypotheses_count"]}


def provider_projection(name, value):
    if name == "canonical_continuity":
        return _root_projection(value)
    if name == "claimant_terminal":
        return _terminal_projection(value)
    if name == "global_user_branches":
        return _branch_projection(value)
    return value


class Controller:
    """Owns provider invocation after the machine-context gate opens."""
    def __init__(self, corpus):
        if not corpus.get("search_open"):
            raise AssertionError("XIANTIAN_MACHINE_CONTEXT_MUST_OPEN_FIRST")
        self.corpus_sha256 = corpus["corpus_sha256"]
        self.records = []
        self.hashes = {}

    def call(self, name, fn):
        index = len(self.records)
        if index >= len(SCHEDULE) or SCHEDULE[index][0] != name:
            raise AssertionError("XIANTIAN_PROVIDER_SCHEDULE_DRIFT:" + name)
        deps = SCHEDULE[index][1]
        if not set(deps) <= self.hashes.keys():
            raise AssertionError("XIANTIAN_PROVIDER_DEPENDENCY_MISSING:" + name)
        upstream = {key: self.hashes[key] for key in deps}
        output = fn()  # actual provider call, not a post-hoc annotation
        projection = provider_projection(name, output)
        out_hash, output_bytes = _canonical_fingerprint(projection)
        self.records.append({"name": name, "dependencies": list(deps),
            "dependency_output_sha256": upstream,
            "input_dependency_sha256": digest([self.corpus_sha256, upstream]),
            "output_projection_sha256": out_hash, "output_projection_bytes": output_bytes,
            "actual_provider_invoked": True})
        self.hashes[name] = out_hash
        return output


def _verify_schedule(corpus, schedule, result, terminal):
    values = {
        "canonical_continuity": result,
        "docket_subject_binding": result["docket_subject_review"],
        "archive_binding": result["dossier_archive_review"],
        "dossier_responsibility": result["dossier_responsibility_review"],
        "shared_responsibility": result["release_convergence_contract"],
        "zero_origin_claims": result["zero_origin_legal_and_six_route_conduction"],
        "dynamic_source_norm_rights": result["dynamic_source_norm_right_derivation"],
        "procedural_genesis": result["procedural_genesis_and_fee_conduction"],
        "claimant_terminal": terminal, "global_user_branches": terminal["user_decision_delivery"],
    }
    expected = Controller(corpus)
    # Verify actual call receipt against the final immutable provider projections.
    # The replay invokes these read-only projections, not the source compilers.
    for name, _ in SCHEDULE:
        expected.call(name, lambda v=values[name]: v)
    if schedule != expected.records:
        raise AssertionError("XIANTIAN_PROVIDER_SCHEDULE_OR_PROJECTION_TAMPERED")


def _source_lock(result, terminal):
    master = result["origin_master_action_ledger"]
    corpus = terminal["machine_context_intake"]
    return {"corpus_sha256": corpus["corpus_sha256"],
            "original_action_sha256": digest(master["actions"]),
            "responsibility_sha256": digest(result["responsibility_ledger"]),
            "branch_inventory_sha256": digest(_branch_projection(terminal["user_decision_delivery"])),
            "source_occurrence_ids": list(corpus["source_occurrence_ids"]),
            "source_root_by_occurrence": {d["doc_id"]: d["source_root"] for d in corpus["sources"]},
            "original_action_ids": [x["action_id"] for x in master["actions"]],
            "original_responsibility_path_ids": list(master["shared_liability_path_ids"])}


def _initial_values(dimensions, limit):
    # Ordered prefix tree, not itertools materialization of 2^n leaves.
    out, frontier = [], []
    def walk(i, prefix, parent_code):
        if len(out) >= limit:
            frontier.append({"prefix": dict(prefix), "depth": i,
                "remaining_hypothetical_combinations": prod(len(x["initial"]) for x in dimensions[i:]),
                "reason": "INITIAL_PREFIX_BUDGET_NOT_EXPANDED"})
            return
        if i == len(dimensions):
            out.append(dict(prefix))
            return
        d = dimensions[i]
        for child in _ROUTES.children(parent_code,i):
            bit = (child >> i) & 1
            if bit in d["initial"]:
                walk(i + 1, prefix + [(d["id"], bit)], child)
    walk(0, [], 0)
    return out, frontier


def _initial_model_values(model, dimensions, limit):
    # Preserve the Xiantian 1/0 generation order within each explicit
    # condition partition. A finite initial budget is shared across declared
    # unknown strata so an earlier unknown condition does not silently erase
    # every possible value of another relevant condition.
    requested=set(model.get("initial_stratify_dimension_ids") or [])
    strata=[d for d in dimensions if d["id"] in requested and len(d["initial"])>1]
    if not strata:
        return (*_initial_values(dimensions,limit),{"method":"XIANTIAN_ORDERED_PREFIX","stratified_dimensions":[]})
    partitions=[{}]
    for d in strata:
        partitions=[{**p,d["id"]:bit} for p in partitions for bit in (1,0) if bit in d["initial"]]
    quotient,remainder=divmod(limit,len(partitions))
    values,frontier=[],[]
    for i,part in enumerate(partitions):
        local=[{**d,"initial":[part[d["id"]]]} if d["id"] in part else d for d in dimensions]
        quota=quotient+int(i<remainder)
        if not quota:
            frontier.append({"prefix":{},"depth":0,"fixed_initial_partition":part,
                "remaining_hypothetical_combinations":prod(len(d["initial"]) for d in local),
                "reason":"INITIAL_PARTITION_BUDGET_NOT_EXPANDED"})
            continue
        a,b=_initial_values(local,quota)
        values.extend(a);frontier.extend({**r,"fixed_initial_partition":part} for r in b)
    if len(values)+sum(f["remaining_hypothetical_combinations"] for f in frontier)!=prod(len(d["initial"]) for d in dimensions):
        raise AssertionError("XIANTIAN_PARTITION_PREFIX_COVERAGE_NOT_CONSERVED")
    return values,frontier,{"method":"XIANTIAN_ORDER_WITH_DECLARED_UNKNOWN_CONDITION_PARTITIONS",
        "stratified_dimensions":[d["id"] for d in strata],"partition_count":len(partitions),
        "not_route_preference_or_skipped_unknown":True}


def _provider_order(specs):
    order, pending = [], list(specs)
    while pending:
        ready = [name for name in pending if set(specs[name]["depends_on"]) <= set(order)]
        if not ready:
            raise AssertionError("XIANTIAN_PROVIDER_DEPENDENCY_CYCLE_OR_UNKNOWN")
        for name in ready:
            pending.remove(name)
            order.append(name)
    return order


def _check_model(model, source_lock, actor_ids):
    dims = model["dimensions"]
    ids = [d["id"] for d in dims]
    if not dims or len(set(ids)) != len(ids):
        raise AssertionError("XIANTIAN_DIMENSION_ID_COLLISION_OR_EMPTY")
    ds = set(ids)
    sources = set(source_lock["source_occurrence_ids"])
    if not set(model["evidence_refs"]) <= sources:
        raise AssertionError("XIANTIAN_MODEL_SOURCE_OUTSIDE_CORPUS")
    root_by_id = source_lock["source_root_by_occurrence"]
    if not set(model.get("source_roots") or []) <= {root_by_id[d] for d in model["evidence_refs"]}:
        raise AssertionError("XIANTIAN_MODEL_SOURCE_ROOT_DRIFT")
    if not set(model["original_action_ids"]) <= set(source_lock["original_action_ids"]):
        raise AssertionError("XIANTIAN_MODEL_ACTION_OUTSIDE_ROOT")
    if not set(model["original_path_ids"]) <= set(source_lock["original_responsibility_path_ids"]):
        raise AssertionError("XIANTIAN_MODEL_PATH_OUTSIDE_ROOT")
    for dim in dims:
        domain = dim["initial"]
        if not domain or len(domain) != len(set(domain)) or any(type(v) is not int or v not in (0,1) for v in domain):
            raise AssertionError("XIANTIAN_BAD_BINARY_CONDITION_DOMAIN")
        if dim.get("actor_ref") is not None and dim["actor_ref"] not in actor_ids:
            raise AssertionError("XIANTIAN_DIMENSION_SUBJECT_NOT_CANONICAL")
        if not set(dim.get("source_refs") or []) <= sources:
            raise AssertionError("XIANTIAN_DIMENSION_SOURCE_OUTSIDE_CORPUS")
    for name, spec in model["providers"].items():
        if not set(spec["reads"]) <= ds:
            raise AssertionError("XIANTIAN_PROVIDER_UNREGISTERED_DIMENSION:" + name)
    _provider_order(model["providers"])


def _evidence_feedback_scope_matches(model, original):
    scope=model["scope"]
    return (original is not None and
        scope.get("action_id")==original.get("action_id") and
        scope.get("case_id")==original.get("case_id") and
        scope.get("source_root")==original.get("source_root") and
        scope.get("source_action_date")==str(original.get("occurred_at") or "")[:10] and
        model.get("original_record_digest")==original.get("source_record_digest"))


def _documentary_scope_matches(scope, original):
    return original is not None and (
        scope.get('action_id')==original.get('action_id') and
        scope.get('case_id')==original.get('case_id') and
        scope.get('source_root')==original.get('source_root') and
        scope.get('source_action_date')==str(original.get('occurred_at') or '')[:10] and
        scope.get('source_record_digest')==original.get('source_record_digest') and
        scope.get('actor_ids')==original.get('actor_ids') and
        scope.get('evidence_refs')==original.get('evidence_refs'))


def _check_evidence_feedback_scope(model, action_root):
    scope=model["scope"];original=action_root.get(scope.get("action_id"))
    if not _evidence_feedback_scope_matches(model,original):
        raise AssertionError("XIANTIAN_EVIDENCE_MODEL_ORIGINAL_SCOPE_DRIFT")
    if scope.get('review_kind') in ('DOCUMENTARY_DATE_VARIANTS','DOCUMENTARY_PROCEDURAL_SCOPE'):
        scopes=model.get('comparison_action_scopes') or []
        if len(scopes)!=len({s['action_id'] for s in scopes}) or sorted(s['action_id'] for s in scopes)!=model['original_action_ids']:
            raise AssertionError('DOCUMENTARY_REVIEW_ORIGINAL_SCOPE_LIST_DRIFT')
        all_paths=set();all_sources=set();byid={}
        for peer in scopes:
            action=action_root.get(peer['action_id'])
            if not _documentary_scope_matches(peer,action):
                raise AssertionError('DOCUMENTARY_REVIEW_ORIGINAL_PEER_SCOPE_DRIFT')
            paths={p for group in action['responsibility_exact_path_ids_by_domain'].values() for p in group}
            if paths!=set(peer['original_path_ids']):raise AssertionError('DOCUMENTARY_REVIEW_ORIGINAL_PEER_PATH_DRIFT')
            all_paths.update(paths);all_sources.update(action.get('evidence_refs',[]));byid[peer['action_id']]=peer
        if all_paths!=set(model['original_path_ids']) or not set(model['evidence_refs'])<=all_sources:
            raise AssertionError('DOCUMENTARY_REVIEW_ORIGINAL_SOURCE_PATH_DRIFT')
        if model.get('declared_actor_ref') is not None and model['declared_actor_ref'] not in original.get('actor_ids',[]):
            raise AssertionError('DOCUMENTARY_REVIEW_ORIGINAL_ACTOR_DRIFT')
        for report in model['source_field_audit']:
            peer=byid.get(report['original_action_id'])
            if (not peer or report['source_case_id']!=peer['case_id'] or
                report['original_action_digest']!=peer['source_record_digest'] or
                report['source_anchor']['doc_id'] not in peer['evidence_refs']):
                raise AssertionError('DOCUMENTARY_REVIEW_REPORT_PEER_DRIFT')
        return
    if scope.get('review_kind')=='DOCUMENTARY_CARRIER' and not _EVIDENCE_FEEDBACK.carrier_scope_matches(model,original):
        raise AssertionError('DOCUMENTARY_CARRIER_SCOPE_DRIFT')
    original_paths={p for paths in original.get("responsibility_exact_path_ids_by_domain",{}).values() for p in paths}
    if (model.get("original_action_ids")!=[original["action_id"]] or
        set(model.get("original_path_ids",[]))!=original_paths or
        not set(model["evidence_refs"])<=set(original.get("evidence_refs") or []) or
        (scope.get('review_kind')!='DOCUMENTARY_CARRIER' and
         model.get("declared_actor_ref") not in original.get("actor_ids",[]))):
        raise AssertionError("XIANTIAN_EVIDENCE_MODEL_ORIGINAL_ACTION_PATH_SOURCE_OR_ACTOR_DRIFT")


def _inventory(branches, models, action_root=None):
    items = []
    for branch in branches:
        acts = branch.get("original_actions") or []
        action_ids = {a["action_id"] for a in acts}
        path_ids = {p for by_domain in (branch.get("original_paths_by_exact_action") or {}).values()
                    for paths in by_domain.values() for p in paths}
        ctx = branch.get("source_context") or {}
        # Recover only exact metadata from the canonical original action, not
        # from a file title, a person name or another action in the same case.
        # This is provenance for review, not proof that the reported conduct occurred.
        exact_source_actions=[]
        if action_root is not None:
            for a in acts:
                original=action_root.get(a["action_id"])
                if original is None or any(a.get(k)!=original.get(k) for k in
                    ("case_id","actor_ids","occurred_at","source_root","source_record_digest","evidence_refs")):
                    raise AssertionError("XIANTIAN_BRANCH_ORIGINAL_ACTION_SCOPE_DRIFT")
                exact_paths=(branch.get("original_paths_by_exact_action") or {}).get(a["action_id"])
                if exact_paths!=original.get("responsibility_exact_path_ids_by_domain"):
                    raise AssertionError("XIANTIAN_BRANCH_ORIGINAL_ACTION_PATH_DRIFT")
                exact_source_actions.append({k:deepcopy(original.get(k)) for k in
                    ("action_id","case_id","actor_ids","occurred_at","source_root","source_record_digest","evidence_refs")})
        source_cases={a["case_id"] for a in exact_source_actions if a.get("case_id")}
        source_case=(next(iter(source_cases)) if len(source_cases)==1 and
                     all(a.get("case_id") in source_cases for a in exact_source_actions) else None)
        explicit_case=ctx.get("case_id")
        # A conflicting explicit scope must stay visible and must not be used
        # to connect the new action-scoped adapter.
        scope_conflict=bool(explicit_case is not None and source_case is not None and explicit_case!=source_case)
        binding = []
        for model in models:
            exact_action = action_ids & set(model["original_action_ids"])
            exact_path = path_ids & set(model["original_path_ids"])
            if model.get("adapter")=="EVIDENCE_FEEDBACK":
                # Never connect by same case, source document or actor alone.
                # All original IDs and their case/root/date/hash must agree.
                scope=model["scope"]
                if scope.get('review_kind')=='DOCUMENTARY_PROCEDURAL_SCOPE' and branch['family']==('PARTY_REPORTED_PROCEEDING_LINK_REVIEW' if scope.get('party_comparison_only') else 'ORIGINAL_PROCEEDING_LINK_REVIEW'):
                    matching=[r for r in model['source_field_audit'] if r['exact_relation_record_sha256']==branch['source_reference']['source_record_sha256']]
                    if len(matching)==1:
                        match=matching[0]
                        binding.append({'model_id':model['model_id'],'exact_action_ids':[],
                            'exact_path_ids':[],'exact_scope':True,'same_docket_conditional_edge':False,
                            'matched_component_model_ids':[model['model_id']],
                            'exact_original_procedural_source_link_id':match['relation_id'],
                            'original_action_report_not_proven_fact':True})
                    continue
                if scope.get('party_comparison_only'):
                    continue
                if scope.get('review_kind') in ('DOCUMENTARY_DATE_VARIANTS','DOCUMENTARY_PROCEDURAL_SCOPE'):
                    peers={s['action_id']:s for s in model['comparison_action_scopes']}
                    relevant=[a for a in exact_source_actions if a['action_id'] in exact_action and
                              _documentary_scope_matches(peers[a['action_id']],a)]
                else:
                    relevant=[a for a in exact_source_actions if a["action_id"] in exact_action and
                              _evidence_feedback_scope_matches(model,a)]
                if len(relevant)==1 and not scope_conflict and (not model["original_path_ids"] or exact_path):
                    a=relevant[0]
                    if ctx.get("actor_id") is not None and ctx["actor_id"] not in a["actor_ids"]:
                        continue
                    binding.append({"model_id":model["model_id"],"exact_action_ids":[a["action_id"]],
                        "exact_path_ids":sorted(exact_path),"exact_scope":True,"same_docket_conditional_edge":False,
                        "matched_component_model_ids":[model["model_id"]],
                        "exact_original_action_source_scope":deepcopy(a),
                        "original_action_report_not_proven_fact":True})
                continue
            # A composed state still has exact constituent scope identities.
            # Do not replace those with the case number or infer actor identity.
            components=model.get("component_models") or [model]
            if isinstance(components,dict):components=list(components.values())
            scope_keys = ("case_id", "volume_id", "batch_id", "item_code", "document_id")
            exact_scope=False; docket_edge=False; matched_components=[]
            for component in components:
                scope=component["scope"]
                same_scope=all(k in ctx and k in scope and ctx[k]==scope[k] for k in scope_keys)
                if same_scope and component.get("adapter")=="DOSSIER":
                    same_scope=ctx.get("actor_id")== (component.get("actors") or {}).get("HANDLER")
                same_docket=(branch["family"]=="DOCKET_CONDITIONAL_PROCEDURAL_EDGE" and
                     component.get("adapter")=="DOCKET" and ctx.get("case_id")==scope.get("case_id"))
                if (same_scope or same_docket or action_ids & set(component["original_action_ids"])
                     or path_ids & set(component["original_path_ids"])):
                    matched_components.append(component["model_id"])
                exact_scope=exact_scope or same_scope;docket_edge=docket_edge or same_docket
            if exact_action or exact_path or exact_scope or docket_edge:
                binding.append({"model_id": model["model_id"], "exact_action_ids": sorted(exact_action),
                                "exact_path_ids": sorted(exact_path), "exact_scope": exact_scope,
                                "same_docket_conditional_edge": docket_edge,
                                "matched_component_model_ids":matched_components})
        items.append({"branch_id": branch["branch_id"], "family": branch["family"],
            "source_reference": branch["source_reference"],
            "linked_original_action_ids": sorted(action_ids),
            "linked_original_action_actor_ids": sorted({v for a in acts for v in a.get("actor_ids", [])}),
            "explicit_source_subject_id_not_assignment": ctx.get("actor_id"),
            "original_path_ids": sorted(path_ids),
            "case_scope": None if scope_conflict else explicit_case if explicit_case is not None else source_case,
            "case_scope_origin": ("EXPLICIT_CONFLICT_WITH_ORIGINAL_ACTION_PENDING" if scope_conflict else
                "EXPLICIT_BRANCH_SOURCE_CONTEXT" if explicit_case is not None else
                "EXACT_ORIGINAL_ACTION_SOURCE_BOUND" if source_case is not None else "UNRESOLVED"),
            "explicit_case_scope_not_verified": explicit_case,
            "explicit_scope_conflict_with_original_action": scope_conflict,
            "exact_original_action_source_scope_records": exact_source_actions,
            "original_action_source_scope_is_not_new_attribution_or_transition": True,
            "dynamic_dependency_bindings": binding,
            "dynamic_coverage": "EXPLICIT_CONDITION_REVIEW_LINK" if binding else
                              "ORIGINAL_CONDITIONAL_BRANCH_RETAINED_NO_TYPED_DYNAMIC_DEPENDENCY_YET"})
    if len(items) != len({x["branch_id"] for x in items}):
        raise AssertionError("XIANTIAN_BRANCH_ID_CONSERVATION")
    return items


def _options(provider_outputs):
    answer = {}
    for out in provider_outputs.values():
        for opt in out.get("options") or []:
            if opt["option_id"] in answer:
                raise AssertionError("XIANTIAN_DUPLICATE_OPTION_ID")
            answer[opt["option_id"]] = opt
    return answer


def _changes(before, after):
    # Per subject and role: option sets, not calibrated social-strength scores.
    def by_owner(opts):
        groups = {}
        for oid, o in opts.items():
            key = (o.get("actor_ref"), o["procedural_role"])
            groups.setdefault(key, set()).add(oid)
        return groups
    a, b = by_owner(before), by_owner(after)
    keys = sorted(a.keys() | b.keys(), key=lambda k: (str(k[0]), k[1]))
    return [{"actor_ref": k[0], "procedural_role": k[1],
             "gained_conditional_option_ids": sorted(b.get(k, set()) - a.get(k, set())),
             "lost_conditional_option_ids": sorted(a.get(k, set()) - b.get(k, set())),
             "retained_conditional_option_ids": sorted(a.get(k, set()) & b.get(k, set())),
             "not_a_change_in_adjudicated_rights_or_strength_score": True}
            for k in keys]


def _explore(model, calculator, lock, actor_ids, linked_ids, budget=None, *, force_full_provider_recompute=False):
    budget = ({**BUDGET, **({"initial_states_per_model":16,"states_per_model":160,"transitions_per_model":480,"action_depth":8} if model.get("adapter")=="COMPOSITE" else {})}) if budget is None else budget
    _check_model(model, lock, actor_ids)
    dims, specs = model["dimensions"], deepcopy(model["providers"])
    # Global fine-grained branch references depend on every scoped provider.
    specs["EXISTING_PATH_REVIEW"] = {"reads": [], "depends_on": list(specs)}
    order = _provider_order(specs)
    dim_ids = [d["id"] for d in dims]
    weight_graph = _WEIGHTS.graph(model,specs,lock)
    operand_edges = {e["edge_id"]:e for e in weight_graph["edges"]}
    review_plan=model.get("downstream_route_bindings") or []
    review_providers=sorted({p for b in review_plan for p in b["provider_names"]})
    route_geometry = _ROUTES.RouteGeometry(model,specs,weight_graph)
    model_hash = digest(model)
    cache, state_by_code = {}, {}
    options_by_state = {}
    downstream_cache={}
    downstream_metrics={"actual_review_calculations":0,"exact_cached_review_reuses":0}
    states, edges, frontier, q = [], [], [], deque()
    stats = {"actual_fine_calculation_calls": 0, "cached_provider_reuses": 0,
             "cached_state_reuses": 0, "computed_input_output_bytes": 0,
             "reused_input_output_bytes": 0, "naive_recompute_input_output_bytes": 0}
    source_hash = lock["corpus_sha256"]
    root_namespace = digest(lock)
    history_sensitive=set(model.get("history_sensitive_dimension_ids") or [])
    if not history_sensitive <= set(dim_ids):
        raise AssertionError("XIANTIAN_CAUSE_HISTORY_DIMENSION_NOT_REGISTERED")
    dim_map={d["id"]:d for d in dims}

    def initial_history(values):
        return {d:{"kind":"INITIAL_CONDITIONAL_OR_REPORTED_CAUSE","condition_id":d,
                "source_refs":dim_map[d].get("source_refs") or [],
                "epistemic_state":dim_map[d]["epistemic_state"]}
                for d in sorted(history_sensitive) if values[d]==1}

    def next_history(before,opt,next_values):
        hist=deepcopy(before["active_causal_provenance"])
        for d in sorted(history_sensitive & set(opt["changes"])):
            if next_values[d]:
                hist[d]={"kind":"HYPOTHETICAL_CAUSE_ESTABLISHING_OPTION","condition_id":d,
                    "option_id":opt["option_id"],"actor_ref":opt.get("actor_ref"),
                    "procedural_role":opt["procedural_role"],
                    "source_refs":opt.get("source_refs") or model["evidence_refs"],
                    "condition_sha256":digest(opt["conditions"]),"not_observed_fact":True}
            else:
                hist.pop(d,None)
        return hist

    def run_provider(name, projection, upstream, history):
        # The same bottom-up Xiantian branch is the actual source of each
        # declared provider operand; no independent raw-value reading.
        routed_values = route_geometry.provider_values(name,projection)
        weighted_input = _WEIGHTS.provider_input(weight_graph,name,routed_values,upstream,specs[name],edge_map=operand_edges)
        inp,previous = weighted_input["values"],weighted_input["upstream"]
        # Exact changed operand/source version controls cache identity, not a
        # guessed weighted score or removal of zero-weight dependency edges.
        relevant_history={d:history[d] for d in specs[name]["reads"] if d in history_sensitive and d in history}
        # Related active causal provenance remains part of the provider's effective
        # dependency even when the visible numeric assignment is identical.
        input_hash = digest([root_namespace, model_hash, name, weighted_input["source_weight_sha256"],
                             weighted_input["declared_operand_sha256"],inp,previous,relevant_history])
        key = (name, input_hash)
        input_bytes = _canonical_fingerprint({"condition_values": inp, "dependency_outputs": previous})[1]
        downstream_rows=None;downstream_receipt={}
        if name=="EXISTING_PATH_REVIEW":
            plan,used=review_plan,review_providers
            # Exact relevant provider outputs and cause history drive the
            # downstream child calculation inside the existing provider call.
            # The old provider projection can be reused independently: the
            # branch-specific result has its OWN input/output fingerprint.
            downstream_input=digest([root_namespace,model_hash,plan,{p:previous[p] for p in used},history])
            if downstream_input in downstream_cache and not force_full_provider_recompute:
                downstream_rows=downstream_cache[downstream_input]
                downstream_metrics["exact_cached_review_reuses"]+=1
            else:
                downstream_rows=_DOWNSTREAM_ROUTES.calculate(model,previous,history,root_namespace)
                downstream_cache[downstream_input]=downstream_rows
                downstream_metrics["actual_review_calculations"]+=1
            downstream_receipt={"downstream_child_calculation_function":"xiantian_downstream_routes.calculate",
                "downstream_review_input_sha256":downstream_input,
                "downstream_review_output_sha256":digest(downstream_rows),
                "downstream_review_operand_provider_names":used,
                "downstream_review_registered_branch_count":len(plan),
                "downstream_review_source_namespace_sha256":root_namespace,
                "downstream_review_causal_provenance_sha256":digest(history)}
        if key in cache and not force_full_provider_recompute:
            output, rec = cache[key]
            stats["cached_provider_reuses"] += 1
            stats["reused_input_output_bytes"] += rec["input_output_bytes"]
            stats["naive_recompute_input_output_bytes"] += rec["input_output_bytes"]
            return output, {**rec, **downstream_receipt, "execution": "CACHED_IDENTICAL_DECLARED_INPUT"}, downstream_rows
        if name == "EXISTING_PATH_REVIEW":
            choices = _options(previous)
            output = {"options": [], "effects": [],
                "related_existing_branch_ids_to_recheck_not_activate_ref": "model.related_existing_branch_ids",
                "related_existing_branch_ids_sha256": digest(linked_ids),
                "related_existing_branch_count": len(linked_ids),
                "currently_conditional_option_ids": sorted(choices),
                "preserves_statutory_thresholds_and_original_branches": True}
        else:
            output = calculator(model, name, inp, previous)
        if not isinstance(output, dict) or not isinstance(output.get("options"), list):
            raise AssertionError("XIANTIAN_INVALID_FINE_PROVIDER_OUTPUT")
        for opt in output["options"]:
            if opt.get("actor_ref") is not None and opt["actor_ref"] not in actor_ids:
                raise AssertionError("XIANTIAN_OPTION_SUBJECT_NOT_CANONICAL")
            if opt.get("no_external_action") is not True:
                raise AssertionError("XIANTIAN_OPTION_ACTUAL_EXECUTION_FORBIDDEN")
            for k, v in opt["conditions"].items():
                if k not in inp or inp[k] != v or v not in (0, 1):
                    raise AssertionError("XIANTIAN_OPTION_UNSATISFIED_OR_UNDECLARED_CONDITION")
            if any(k not in dim_ids or v not in (0, 1) for k, v in opt["changes"].items()):
                raise AssertionError("XIANTIAN_OPTION_CHANGE_OUTSIDE_TYPED_DIMENSIONS")
        output_sha, output_bytes = _canonical_fingerprint(output)
        amount = input_bytes + output_bytes
        rec = {"provider": name, "declared_reads": list(specs[name]["reads"]),
               "dependency_names": list(specs[name]["depends_on"]),
               "weight_source_sha256":weighted_input["source_weight_sha256"],
               "declared_operand_sha256":weighted_input["declared_operand_sha256"],
               "unique_declared_operand_count":weighted_input["unique_declared_operand_count"],
               "causal_dependency_sha256":digest(relevant_history),
               "causal_dependency_dimension_ids":sorted(relevant_history),
               "input_sha256": input_hash, "output_sha256": output_sha,
               "input_output_bytes": amount, "execution": "ACTUAL_CALCULATION"}
        cache[key] = (output, rec)
        stats["actual_fine_calculation_calls"] += 1
        stats["computed_input_output_bytes"] += amount
        stats["naive_recompute_input_output_bytes"] += amount
        return output, {**rec,**downstream_receipt}, downstream_rows

    def state(values, depth, history):
        projection = route_geometry.project(values)
        code = projection[-1]
        cause_hash=digest(history)
        key=(code,cause_hash)
        if key in state_by_code:
            stats["cached_state_reuses"] += 1
            return state_by_code[key], False
        if len(states) >= budget["states_per_model"]:
            return None, False
        outputs, trace = {}, []
        review_rows=None;review_receipt={}
        for name in order:
            outputs[name], entry, child_rows = run_provider(name, projection, outputs,history)
            if name=="EXISTING_PATH_REVIEW":
                review_rows=child_rows;review_receipt={k:v for k,v in entry.items() if k.startswith("downstream_")}
            trace.append(entry)
        row = {"state_id": digest([root_namespace,model_hash,weight_graph["rule_sha256"],code,cause_hash])[:32], "code": code, "bits_high_to_low": format(code, f"0{len(dims)}b"),
               "active_causal_provenance":deepcopy(history),"active_causal_provenance_sha256":cause_hash,
               "prefix_state_codes": list(projection),
               "condition_values": dict(values), "first_depth": depth,
               "source_corpus_sha256": source_hash, "source_root_namespace_sha256": root_namespace, "typed_model_sha256": model_hash,
               "provider_outputs": outputs, "provider_trace": trace,
               "downstream_condition_reviews":review_rows, "downstream_review_receipt":review_receipt,
               "no_fact_or_legal_finding": True}
        options_by_state[row["state_id"]] = _options(outputs)
        state_by_code[key] = row
        states.append(row)
        q.append(row)
        return row, True

    initial_values, prefix_frontier, initial_policy = _initial_model_values(model,dims,budget["initial_states_per_model"])
    frontier.extend(prefix_frontier)
    initial_state_ids = []
    for vals in initial_values:
        row, _ = state(vals, 0,initial_history(vals))
        if row is not None:
            initial_state_ids.append(row["state_id"])
        else:
            frontier.append({"condition_values": vals, "reason": "STATE_BUDGET_INITIAL_NOT_EXPANDED"})
    while q:
        before = q.popleft()
        options = options_by_state[before["state_id"]]
        for option_id, opt in options.items():
            next_values = {**before["condition_values"], **opt["changes"]}
            next_causes=next_history(before,opt,next_values)
            code = route_geometry.project(next_values)[-1]
            pending = {"from_state_id": before["state_id"], "option_id": option_id,
                       "target_state_code": code,"target_active_causal_provenance_sha256":digest(next_causes),
                       "conditions": opt["conditions"],
                       "changes": opt["changes"], "actor_ref": opt.get("actor_ref"),
                       "procedural_role": opt["procedural_role"], "source_refs": opt.get("source_refs",model["evidence_refs"]),
                       "source_corpus_sha256": source_hash, "option_sha256": digest(opt)}
            if before["first_depth"] >= budget["action_depth"]:
                frontier.append({**pending, "reason": "ACTION_DEPTH_BUDGET_NOT_EXPANDED"})
                continue
            if len(edges) >= budget["transitions_per_model"]:
                frontier.append({**pending, "reason": "TRANSITION_BUDGET_NOT_EXPANDED"})
                continue
            after, new = state(next_values, before["first_depth"] + 1,next_causes)
            if after is None:
                frontier.append({**pending, "reason": "STATE_BUDGET_NOT_EXPANDED"})
                continue
            old_trace = {r["provider"]: r for r in before["provider_trace"]}
            new_trace = {r["provider"]: r for r in after["provider_trace"]}
            propagation = []
            for name in order:
                b, a = old_trace[name], new_trace[name]
                changed = b["input_sha256"] != a["input_sha256"]
                propagation.append({"provider": name, "before_input_sha256": b["input_sha256"],
                    "after_input_sha256": a["input_sha256"], "before_output_sha256": b["output_sha256"],
                    "after_output_sha256": a["output_sha256"],
                    "inputs_changed": changed, "outputs_changed": b["output_sha256"] != a["output_sha256"],
                    "execution": a["execution"] if new else "REUSED_CANONICAL_STATE_OUTPUT",
                    "reason": ("DECLARED_CONDITION_OR_UPSTREAM_CHANGED" if changed else
                               "DECLARED_CONDITIONS_AND_UPSTREAM_IDENTICAL")})
            after_options = options_by_state[after["state_id"]]
            edge = {**pending, "transition_id": str(len(edges)), "to_state_id": after["state_id"],
                    "xor_change_mask": before["code"] ^ after["code"],
                    "changed_dimension_ids": [k for k in dim_ids if before["condition_values"][k] != next_values[k]],
                    "provider_propagation": propagation,
                    "by_subject_conditional_option_changes": _changes(options, after_options),
                    "distinct_action_path_retained_even_if_destination_shared": True,
                    "no_external_action": True, "hypothetical_not_observed": True,
                    "decision_owner": "USER", "selected_branch_id": None, "user_judgment": None}
            assert before["code"] ^ edge["xor_change_mask"] == after["code"]
            edge["downstream_review_changes"] = _DOWNSTREAM_ROUTES.changes(before["downstream_condition_reviews"],after["downstream_condition_reviews"])
            edges.append(edge)

    # The same window must remain measurable when its last option closes.
    # Resolve the role inventory once, without rerunning or inferring providers.
    roles = _WEIGHTS.task_roles(model, (opt for opts in options_by_state.values() for opt in opts.values()))
    state_by_id = {s["state_id"]: s for s in states}
    for s in states:
        s["dependency_weight_indicators"] = _WEIGHTS.state_indicators(
            model, weight_graph, s["provider_outputs"], roles=roles)
    adjacency = {}
    for edge in edges:
        before, after = state_by_id[edge["from_state_id"]], state_by_id[edge["to_state_id"]]
        opt = options_by_state[edge["from_state_id"]][edge["option_id"]]
        edge["influence_weight_trace"] = _WEIGHTS.transition(
            model, weight_graph, lock, before, after, opt, edge["provider_propagation"])
        edge["route_hierarchy_change"] = route_geometry.transition(before, after, edge)
        adjacency.setdefault(edge["from_state_id"], set()).add(edge["to_state_id"])
    def reaches(start, target):
        stack, seen = [start], set()
        while stack:
            p = stack.pop()
            if p == target:
                return True
            if p not in seen:
                seen.add(p)
                stack.extend(adjacency.get(p, ()))
        return False
    cycles = []
    for edge in edges:
        if reaches(edge["to_state_id"], edge["from_state_id"]):
            cycles.append({"transition_id": edge["transition_id"], "from_state_id": edge["from_state_id"],
                           "to_state_id": edge["to_state_id"], "reason": "REACHABLE_REPEATED_STATE_NOT_INFINITE_RECALCULATION"})
    return {"model_id": model["model_id"], "adapter": model["adapter"], "scope": model["scope"],
            "definition": model, "typed_model_sha256": model_hash,
            "dependency_weight_graph": weight_graph,
            "route_hierarchy": route_geometry.summary(states,edges,frontier),
            "dynamic_balance_detection": _ROUTE_BALANCE.analyze(model,states,edges,frontier,cycles),
            "dimension_count": len(dims), "mathematical_state_capacity": 1 << len(dims),
            "initial_condition_combination_count": prod(len(d["initial"]) for d in dims),
            "initial_state_ids": initial_state_ids,"initial_expansion_policy":initial_policy,
            "states": states, "transitions": edges, "frontier": frontier, "cycles": cycles,
            "related_existing_branch_ids": linked_ids, "budget": dict(budget),
            "metrics": stats, "downstream_review_metrics":downstream_metrics, "scope_not_all_possible_real_world_outcomes": True}


def _route_system_detection(inventory, explored, model_frontier, unresolved, connection_audit, route_index):
    """One controller, explicit scope coverage; no second state vector or sum.

    An actual conditional graph can contain local sinks, active loops, exits,
    and unresolved ranges simultaneously. A product of unlinked scopes is not
    established by a shared integer projection or case number.
    """
    responses = _ROUTE_BALANCE.branch_responses(explored, route_index)
    scope_rows=[]
    for m in explored:
        detected=m["dynamic_balance_detection"]
        c=detected["conditional_graph_classification"]
        scope_rows.append({"model_id":m["model_id"],"scope":m["scope"],
            "adapter":m["adapter"],"source_epoch_sha256":detected["source_epoch_sha256"],
            "finite_graph_scope_status":c["finite_graph_scope_status"],
            "conditional_coverage_complete":c["conditional_coverage_complete"],
            "active_state_count":len(c["active_state_ids"]),
            "unexpanded_or_unknown_state_count":len(c["remaining_unexpanded_or_unknown_state_ids"]),
            "closed_active_component_count":len(c["local_closed_active_component_ids"]),
            "conditional_no_option_sink_component_count":len(c["local_no_option_sink_component_ids"]),
            "has_cyclic_activity":c["has_cyclic_activity"],
            "conditional_restart_or_reopen_transition_count":c["conditional_restart_or_reopen_transition_count"],
            "conditional_restart_or_reopen_frontier_refs":c["conditional_restart_or_reopen_frontier_refs"],
            **responses[m["model_id"]],
            "hierarchy_link_count":m["route_hierarchy"]["observed_parent_child_link_total"],
            "source_binding_lookup":"models[model_id].route_hierarchy and dynamic_balance_detection"})
    missing=[i["branch_id"] for i in inventory if not i["dynamic_dependency_bindings"] and not i.get("projected_dependency")]
    return {"contract_id":"JWZ_XIANTIAN_ROUTE_SYSTEM_DETECTION_V1",
        "same_xiantian_state_exploration_no_second_system":True,
        "scope_detection":scope_rows,
        "remaining_untyped_original_branch_ids":missing,
        "unexpanded_model_ids":[m["model_id"] for m in model_frontier],
        "unexpanded_source_cause_count":len(unresolved),
        "unlinked_lifecycle_model_ids":[m["model_id"] for m in connection_audit["unlinked_lifecycle_scope_reasons"]],
        "no_unproved_cross_scope_product_or_influence":True,
        "global_real_world_balance":"UNKNOWN_NOT_PROVEN_BY_CONDITIONAL_GRAPHS",
        "global_real_world_balance_proven":False,
        "no_cross_scope_or_cross_unit_weight_sum":True,
        "scope_condition_changes_can_reopen_only_under_own_verified_requirements":True,
        "decision_owner":"USER","selected_branch_id":None,"user_judgment":None}


_MODEL_LIMITS = {"initial_state_ids":"initial_states_per_model",
                 "states":"states_per_model","transitions":"transitions_per_model"}


def _remaining_capacity(explored,limits):
    """Use measured states and edges. Debit large composite models in full."""
    return {k:limits["dynamic_models"]*limits[unit]-sum(len(m[k]) for m in explored)
            for k,unit in _MODEL_LIMITS.items()}


def _can_expand_evidence(model,remaining,limits):
    # Keep the first pass intact. A bound review may borrow unused capacity
    # only if a whole normal expansion can be reserved in every dimension.
    return (model.get("adapter")=="EVIDENCE_FEEDBACK" and
            (bool(model.get("downstream_route_bindings")) or
             (model.get("scope",{}).get("review_kind")=="DOCUMENTARY_CARRIER"
              and bool(model.get("original_path_ids")) and bool(model.get("source_observations")))) and
            all(limits[unit]>0 and remaining[k]>=limits[unit] for k,unit in _MODEL_LIMITS.items()))


def build(result, terminal, adapters, schedule, *, _verify_models=None, review_rules=None, actor_perspectives=None):
    corpus = terminal["machine_context_intake"]
    if not corpus.get("search_open"):
        raise AssertionError("XIANTIAN_MACHINE_CONTEXT_MUST_OPEN_FIRST")
    lock = _source_lock(result, terminal)
    actor_ids = {x["actor_id"] for x in result["all_participant_actor_root"]["participants"]}
    models, calculators = [], {}
    for adapter_name, adapter in adapters:
        calculators[adapter_name] = adapter.dynamic_calculate
        for model in adapter.dynamic_models(result):
            model = {**model, "adapter": adapter_name}
            _check_model(model, lock, actor_ids)
            models.append(model)
    calculators["LIFECYCLE"]=_LIFECYCLE.dynamic_calculate
    for model in _LIFECYCLE.dynamic_models(result):
        model={**model,"adapter":"LIFECYCLE"}
        _check_model(model,lock,actor_ids);models.append(model)
    before_connections=[m for m in models if m.get("adapter")=="LIFECYCLE"]
    models,connection_audit=_COMPOSITION.compose(models,result)
    consumed=set(connection_audit["replaced_component_ids"])
    connection_audit["unlinked_lifecycle_scope_reasons"]=[
       {"model_id":m["model_id"],"scope":m["scope"],"source_refs":m["evidence_refs"],
        "reason":"NO_EXACT_VOLUME_BATCH_MATERIAL_AND_SUBJECT_LINK_IN_SOURCE" if not m.get("scope_link_candidates")
                 else "PROPOSED_LINK_NOT_UNIQUELY_SOURCE_VERIFIED_SEE_CONNECTION_AUDIT",
        "no_cross_scope_effect_assumed":True}
       for m in before_connections if m["model_id"] not in consumed]
    calculators["COMPOSITE"]=_COMPOSITION.dynamic_calculate
    # Appended rather than replacing established component models or consuming
    # their expansion budget before existing adapters.
    calculators["EVIDENCE_FEEDBACK"]=_EVIDENCE_FEEDBACK.dynamic_calculate
    action_root={a["action_id"]:a for a in result["origin_master_action_ledger"]["actions"]}
    reviews={}
    for model in _EVIDENCE_FEEDBACK.dynamic_models(result, reviews=reviews):
        model={**model,"adapter":"EVIDENCE_FEEDBACK"}
        _check_model(model,lock,actor_ids)
        _check_evidence_feedback_scope(model,action_root)
        models.append(model)
    for model in models:_check_model(model,lock,actor_ids)
    if len({m["model_id"] for m in models}) != len(models):
        raise AssertionError("XIANTIAN_MODEL_ID_COLLISION")
    inventory = _inventory(terminal["user_decision_delivery"]["branches"], models,action_root)
    records = {}
    branches = terminal["user_decision_delivery"]["branches"]
    models=_DOWNSTREAM_ROUTES.bind(models,inventory,branches,result,terminal,records=records)
    linked = {m["model_id"]: [] for m in models}
    for branch in inventory:
        for d in branch["dynamic_dependency_bindings"]:
            linked[d["model_id"]].append(branch["branch_id"])
    explored, model_frontier, reused_capacity = [], [], []
    for m in models:
        if len(explored) >= BUDGET["dynamic_models"]:
            remaining=_remaining_capacity(explored,BUDGET)
            if not _can_expand_evidence(m,remaining,BUDGET):
                model_frontier.append({"model_id": m["model_id"], "scope": m["scope"],
                    "typed_model": m, "reason": "MODEL_BUDGET_NOT_EXPANDED",
                    "remaining_before_review":remaining})
                continue
            reused_capacity.append({"model_id":m["model_id"],"remaining_before_review":remaining})
        computed = _explore(m, calculators[m["adapter"]], lock, actor_ids, linked[m["model_id"]])
        if _verify_models is not None:
            # Recompute every complete model independently. Compare all values
            # before retaining the already-verified output reference; retaining
            # a second full state/edge graph across all models doubled peak RSS.
            i = len(explored)
            if i >= len(_verify_models) or not _exact_replay(computed,_verify_models[i]):
                raise AssertionError("XIANTIAN_TERMINAL_CONDUCTION_TAMPERED_OR_BRANCH_LOST")
            explored.append(_verify_models[i])
        else:
            explored.append(computed)
        del computed
    if _verify_models is not None and len(explored) != len(_verify_models):
        raise AssertionError("XIANTIAN_TERMINAL_CONDUCTION_TAMPERED_OR_BRANCH_LOST")
    # Original observed events also have explicit dependency coverage. This
    # indexes the existing ledger (not a second ledger); absence of a typed
    # dependency never invents a transition or removes a legal branch.
    route_index=_DOWNSTREAM_ROUTES.index(models,explored,inventory,branches,model_frontier)
    _OPERANDS.apply(route_index, inventory, {b["branch_id"]: b for b in branches}, records,
                    action_root, (terminal.get("constitutional_authority_reverse") or {}).get("per_action_subject_scenarios", {}),
                    models, explored, lock, result.get("procedural_rights_ledger") or [])
    observed_action_coverage = []
    for act in result["origin_master_action_ledger"]["actions"]:
        aid = act["action_id"]
        exact_models = [m["model_id"] for m in models if aid in m["original_action_ids"]]
        contextual_models = [m["model_id"] for m in models if aid in (m.get("requester_context_action_ids") or [])]
        related = [b["branch_id"] for b in inventory if aid in b["linked_original_action_ids"]
                   or aid in b.get("projected_dependency",{}).get("action_ids",[])]
        observed_action_coverage.append({"original_action_id": aid, "source_root": act.get("source_root"),
            "original_evidence_refs": act.get("evidence_refs") or [], "occurred_at": act.get("occurred_at"),
            "actor_ids": act["actor_ids"], "unattributed_not_assigned": not bool(act["actor_ids"]),
            "exact_dynamic_model_ids": exact_models, "contextual_request_model_ids_not_liability_assignment": contextual_models,
            "related_existing_branch_count": len(related), "related_branch_ids_sha256": digest(related),
            "dependency_status": ("EXACT_TYPED_SCOPE_DEPENDENCY" if exact_models else
                "SOURCE_BOUND_REQUEST_CONTEXT_ONLY" if contextual_models else
                "NO_TYPED_TRANSITION_DEPENDENCY_ESTABLISHED_ORIGINAL_ACTION_RETAINED")})
    metrics = {k: sum(s["metrics"][k] for s in explored) for k in
               ("actual_fine_calculation_calls", "cached_provider_reuses", "cached_state_reuses",
                "computed_input_output_bytes", "reused_input_output_bytes", "naive_recompute_input_output_bytes")}
    source_report_cases={}
    for model in models:
        for part in (model.get("component_models") or [model]):
            if part.get("adapter")=="LIFECYCLE":
                source_report_cases.setdefault(part["scope"]["case_id"],set()).add(part["source_report_kind"])
    possible_causes={
        "UNILATERAL_WITHDRAWAL":"同一事项具体本人停止的独立来源、日期、范围；其他主体独立保留",
        "BILATERAL_AGREEMENT":"双方分别的来源与真实合意范围、法定/约定效力和另行重启条件",
        "OBJECTIVE_PAUSE":"具体缺失材料或客观限制与所涉行动的原件关系及解除条件",
        "ADJUDICATION_PERFORMANCE":"对应裁判/程序、履行及行为时法律效力门槛",
        "TEMPORARY_INACTION":"明确本轮暂时无动作的原报告，不能由沉默推断",
    }
    case_ids=sorted({a["case_id"] for a in result["origin_master_action_ledger"]["actions"] if a.get("case_id")})
    unresolved=[]
    for cid in case_ids:
        known=source_report_cases.get(cid,set())
        for cause,condition in possible_causes.items():
            if cause not in known:
                unresolved.append({"case_id":cid,"cause_candidate":cause,
                    "required_source_condition":condition,"actor_ref":None,
                    "status":"UNEXPANDED_NO_TYPED_SOURCE_CONDITION_NOT_ZERO_NOT_FINDING",
                    "numeric_weight":None,"no_action_or_legal_effect_inferred":True})
    review_contract=_REVIEW.contract(reviews, [] if review_rules is None else review_rules,
        (terminal.get("constitutional_authority_reverse") or {}).get("source_citation_reviews") or {})
    _PERSPECTIVE.attach(result, review_contract, actor_perspectives)
    result0 = {"contract_id": CONTRACT_ID, "policy": deepcopy(POLICY), "generation": generation(),
        "source_lock": lock, "provider_schedule": deepcopy(schedule), "branch_inventory": inventory,
        "models": explored,
        "same_conductor_balance_and_cross_scope": {
           "contract_id":"JWZ_SAME_XIANTIAN_DYNAMIC_BALANCE_V1","same_original_ledger_and_state_scheduler":True,
           "connection_audit":connection_audit,
           "global_equilibrium_or_legal_termination_not_inferred_from_zero":True,
           "unknown_or_unlinked_scope_not_closed":True,
           "lifecycle_model_ids":[m["model_id"] for m in models if m["adapter"]=="LIFECYCLE"],
           "joint_model_ids":[m["model_id"] for m in models if m["adapter"]=="COMPOSITE"],
           "observation_without_typed_dependency_retained_unknown":True,
           "unexpanded_cause_condition_frontier":unresolved,
           "unexpanded_cause_scope_unknown_not_activated":True,
           "all_activities_and_legal_effects_separate_from_zero_measurement":True,
           "real_world_all_possible_paths_not_exhausted":True,
           "decision_owner":"USER","selected_branch_id":None,"user_judgment":None},
        "route_system_detection": _route_system_detection(inventory,explored,model_frontier,unresolved,connection_audit,route_index),
        "downstream_route_delivery_index": route_index,
        "dependency_weight_contract":_WEIGHTS.contract(inventory,explored,models,model_frontier,
            terminal["user_decision_delivery"]["branches"],route_index=route_index, proposition_review=review_contract),
        "coverage": {"registered_conditional_branches": len(inventory),
            "branches_with_calculated_condition":route_index["status_counts"].get("EXACT_TYPED_CONDITIONAL_REVIEW_CALCULATED",0),
            "scope_association_includes_source_review_only":True,
            "branches_with_typed_scope_dependencies": sum(bool(x["dynamic_dependency_bindings"] or x.get("projected_dependency")) for x in inventory),
            "branches_retained_without_typed_dynamic_dependencies": sum(not x["dynamic_dependency_bindings"] and not x.get("projected_dependency") for x in inventory),
            "branches_with_projected_material_condition": sum("projected_dependency" in x for x in inventory),
            "registered_dynamic_models": len(models), "expanded_dynamic_models": len(explored),
            "unexpanded_models": model_frontier,
            **({"evidence_capacity_reuse":{
                "protected_first_pass_model_count":BUDGET["dynamic_models"],
                "ordinary_pool_limits":{k:BUDGET["dynamic_models"]*BUDGET[unit] for k,unit in _MODEL_LIMITS.items()},
                "extra_bound_reviews":reused_capacity,
                "remaining_after_review":_remaining_capacity(explored,BUDGET),
                "no_change_to_per_model_or_depth_limits":True}}
               if len(models)>BUDGET["dynamic_models"] else {}),
            "observed_action_dependency_index": observed_action_coverage,
            "unexpanded_state_or_transition_count": sum(len(m["frontier"]) for m in explored),
            "frontier_count_definition": "count of frontier records, including symbolic initial prefixes; not number of distinct real-world outcomes",
            "unexpanded_initial_hypothesis_combinations_in_prefixes": sum(
                f.get("remaining_hypothetical_combinations",0) for m in explored for f in m["frontier"]),
            "whole_real_world_or_all_legal_possibilities_proven_exhaustive": False,
            "all_original_branches_preserved_even_if_unexpanded": True,
            "no_real_model_token_meter_observed": True,
            "byte_metric_definition": "serialized declared local condition inputs and provider outputs; not model tokens or repeated case reading",
            "cache_scope": "one locked full corpus, original action/three-track ledger, typed scope and exact declared input; new original input re-enters machine gate",
            "metrics": metrics,
            "limitations": ["未建立明确 typed condition dependency 的原分支完整保留，不冒称已动态求解",
                "程序图案号仅为阶段线索，分支转换须独立法定条件和真实证据",
                "模拟动作不回写总账，不等于发生、行权、责任或法律效果；新现实回复必须重新完整入库",
                "源与语境锁定，不将未经核验的源报告设为裁断事实；无势力分或概率评分"]}}
    result0['route_system_detection']['perspective_feedback'] = _PERSPECTIVE.route_feedback(
        review_contract, inventory, route_index, lock['corpus_sha256'], action_root)
    if lock != _source_lock(result, terminal):
        raise AssertionError("XIANTIAN_ORIGINAL_ROOT_CHANGED_DURING_CONDUCTION")
    return result0


def _exact_replay(left,right):
    # JSON false and 0.0 both compare equal to 0 under Python's normal ==.
    # Traverse once without serializing a second full graph. Shared, already
    # verified objects need no further work.
    if left is right:return True
    if type(left) is not type(right):return False
    if isinstance(left,dict):
        if len(left)!=len(right):return False
        return all(k in right and _exact_replay(v,right[k]) for k,v in left.items())
    if isinstance(left,(list,tuple)):
        return len(left)==len(right) and all(_exact_replay(x,y) for x,y in zip(left,right))
    return left==right


def validate(result, terminal, adapters, *, review_rules=None, actor_perspectives=None):
    data = terminal.get("xiantian_dynamic_conduction")
    if not isinstance(data, dict):
        raise AssertionError("XIANTIAN_TERMINAL_CONDUCTION_MISSING")
    schedule = data.get("provider_schedule")
    _verify_schedule(terminal["machine_context_intake"], schedule, result, terminal)
    expected_models = data.get("models")
    if not isinstance(expected_models, list) or not _exact_replay(data,build(result, terminal, adapters, schedule, _verify_models=expected_models, review_rules=review_rules, actor_perspectives=actor_perspectives)):
        raise AssertionError("XIANTIAN_TERMINAL_CONDUCTION_TAMPERED_OR_BRANCH_LOST")
    return True
