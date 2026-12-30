"""Typed, source-locked dependency and influence measurements.

These weights describe declared computational dependencies and exact changes
in conditional task sets. They are not empirical social coefficients, personal
strength, proof weight, probabilities, or choices. Unknown is never zero.
"""
from __future__ import annotations

from collections import deque
from copy import deepcopy
from hashlib import sha256
import json

CONTRACT_ID = "JWZ_XIANTIAN_DEPENDENCY_WEIGHT_V1"
POLICY = {
    "decision_owner": "USER", "selected_branch_id": None, "user_judgment": None,
    "no_strength_guilt_or_win_probability": True, "no_cross_unit_aggregation": True,
    "unknown_is_not_zero": True, "not_zero_sum": True,
    "no_ranking_or_deleting_conditional_paths": True,
    "no_inference_of_real_world_causal_strength_from_model": True,
    "no_actual_external_action_or_legal_finding": True,
    "zero_is_relative_to_identical_defined_indicator_and_reference_not_global_balance": True,
}
UNITS = {
    "BINARY_CONDITION_ASSIGNMENT": {"unit": "conditional binary assignment change", "scale": [-1, 0, 1],
        "definition": "new assigned condition minus old assigned condition; sign is truth-assignment direction, not benefit"},
    "DECLARED_DEPENDENCY_OPERAND": {"unit": "distinct declared changed operand", "scale": [0, 1],
        "definition": "one registered input edge; 1 if its exact input changed, 0 if its exact input did not change"},
    "PROVIDER_OUTPUT_REVISION": {"unit": "distinct dependency output revision", "scale": [0, 1],
        "definition": "same provider's before/after output digest equality; 1 means change, not direction of welfare"},
    "CONDITIONAL_TASK_WINDOW_COUNT": {"unit": "distinct conditional option windows", "scale": "integer count; signed difference",
        "definition": "cardinality of exact option ID set in one actor/role and scope, not legal rights, probability or merits"},
}
RULES = {
    "dependency_coefficient": "1 per unique declared computational input edge; not a social or empirical coefficient",
    "allocation": "compare the same declared or observed task roles in every state of this model; actor metadata and provider names do not create roles; joint options counted once",
    "reference": "before state supplies same indicator/actor/scope/source epoch baseline; offset zero if measured equal",
    "signed_delta": "new_count-old_count = gained_count-lost_count; equal-count replacement is not no change",
    "unknown": "missing or conflicting real-world condition/magnitude is null; not zero. Hypothetical assignments remain separate",
    "duplicate": "one canonical directed edge per source/target/indicator/scope; root references deduplicated, distinct documents retained",
    "cycle": "endpoint potential difference; any closed walk has zero net change for a known same-unit same-scope metric; no iterative accumulation",
    "recompute": "compare exact declared operands and source/rule fingerprint; zero-change edges remain; changed dependency inputs recompute or exact-cache reuse",
    "causality": "one hypothetical option may affect several declared inputs; no splitting or multiplying the observed option difference across converging edges",
    "origin_removal": "delete one linked origin in all its dependent recorded propositions; task delta is scope-local, never summed or assigned to a party",
    "user_rules": "no supplied measured empirical coefficient or user allocation convention; no arbitrary coefficients; unknown real magnitude stays null",
}
LEGACY_WEIGHT_COMPARTMENTS = [
    {"provider": "context_engine.search_judgment", "purpose": "keyword/section retrieval after source gate", "reuse_as_impact": False},
    {"provider": "context_engine.rank_causal_consistent_cases/rank_comparable_cases", "purpose": "case-comparison retrieval similarity", "reuse_as_impact": False},
    {"provider": "procedure_rules", "purpose": "document type retrieval preference", "reuse_as_impact": False},
    {"provider": "court_foundation_engine", "purpose": "section retrieval correction", "reuse_as_impact": False},
    {"provider": "live_engine._priority", "purpose": "internal investigation ordering, not user route ranking", "reuse_as_impact": False},
    {"provider": "procedural_genesis_conduction", "purpose": "question review order, not legal proof", "reuse_as_impact": False},
    {"provider": "choice_chain_core", "purpose": "fact-conditioned review priority and separate statutory sentencing conditions", "reuse_as_impact": False},
    {"provider": "anomaly_parasitic_conduction", "purpose": "review cue order/max within source cluster, not proof", "reuse_as_impact": False},
]


def _digest(value):
    return sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                             separators=(",", ":"), default=str).encode("utf-8")).hexdigest()


RULE_SHA256 = _digest([CONTRACT_ID, POLICY, UNITS, RULES])


def _unique(values):
    return list(dict.fromkeys(values))


def measurement(scope_id, source_epoch, subject_key, indicator_id, unit, value=None, *,
                status="UNKNOWN", interval=None, option_ids=None, sources=()):
    """Measured conditional integer or source-backed range; no implied confidence."""
    if unit not in UNITS:
        raise AssertionError("WEIGHT_UNIT_UNREGISTERED")
    numeric = status in ("EXACT_CONDITIONAL", "SOURCE_VERIFIED_NUMERIC")
    if (numeric and type(value) is not int) or (not numeric and value is not None):
        raise AssertionError("WEIGHT_UNKNOWN_OR_CONFLICT_MUST_NOT_BE_NUMERIC")
    if isinstance(sources, (str,bytes)):
        raise AssertionError("WEIGHT_EXPECTED_SOURCE_REFERENCES")
    sources = tuple(sources)
    if any(not isinstance(s,str) or not s.strip() for s in sources):
        raise AssertionError("WEIGHT_INVALID_SOURCE_REFERENCE")
    if interval is not None or status == "SOURCE_BOUNDED_INTERVAL":
        if (status != "SOURCE_BOUNDED_INTERVAL" or not isinstance(interval,(list,tuple)) or len(interval) != 2 or
            any(type(x) is not int for x in interval) or interval[0] > interval[1] or not sources):
            raise AssertionError("WEIGHT_INTERVAL_REQUIRES_COMPARABLE_SOURCE_BOUND")
    if status == "SOURCE_VERIFIED_NUMERIC" and not sources:
        raise AssertionError("WEIGHT_REAL_NUMERIC_REQUIRES_SOURCE")
    if isinstance(option_ids,(str,bytes)):
        raise AssertionError("WEIGHT_INVALID_OPTION_SET")
    raw_options = list(option_ids or [])
    if any(not isinstance(v,str) or not v.strip() for v in raw_options) or len(set(raw_options))!=len(raw_options):
        raise AssertionError("WEIGHT_INVALID_OPTION_SET")
    options = sorted(raw_options)
    if unit == "CONDITIONAL_TASK_WINDOW_COUNT" and numeric and (value != len(options)):
        raise AssertionError("WEIGHT_OPTION_SET_CARDINALITY_NOT_CONSERVED")
    return {"scope_id": scope_id, "source_epoch_sha256": source_epoch,
            "subject_key": subject_key, "indicator_id": indicator_id, "unit": unit,
            "value": value, "status": status, "interval": list(interval) if interval is not None else None,
            "option_ids": options, "source_refs": sorted(set(sources)),
            "not_actual_legal_effect_or_strength": True}


def compare_measurements(before, after, reference_state=None, target_state=None):
    """Never add unrelated scales/subjects/epochs. Unknown has value None."""
    for k in ("scope_id", "source_epoch_sha256", "subject_key", "indicator_id", "unit"):
        if type(before[k]) is not type(after[k]) or before[k] != after[k]:
            raise AssertionError("WEIGHT_INCOMMENSURABLE_METRIC:" + k)
    for row in (before,after):
        # Validate reloaded JSON too. In Python, False == 0 == 0.0.
        measurement(row["scope_id"],row["source_epoch_sha256"],row["subject_key"],
                    row["indicator_id"],row["unit"],row["value"],status=row["status"],
                    interval=row["interval"],option_ids=row["option_ids"],sources=row["source_refs"])
    a, b = before["value"], after["value"]
    gained = sorted(set(after["option_ids"]) - set(before["option_ids"]))
    lost = sorted(set(before["option_ids"]) - set(after["option_ids"]))
    if a is not None and b is not None:
        delta = b - a
        direction = "POSITIVE" if delta > 0 else "NEGATIVE" if delta < 0 else "ZERO"
        zero = ("EQUAL_COUNT_REPLACEMENT_NOT_NO_CHANGE" if (gained or lost) and delta == 0
                else "MEASURED_EQUAL_IN_THIS_INDICATOR" if delta == 0 else None)
        interval = [delta, delta]
        status = "EXACT_COMPARABLE_DELTA"
        if before["unit"] == "CONDITIONAL_TASK_WINDOW_COUNT":
            if (a != len(before["option_ids"]) or b != len(after["option_ids"])
                    or delta != len(gained)-len(lost)):
                raise AssertionError("WEIGHT_OPTION_SET_CARDINALITY_NOT_CONSERVED")
    elif ((a is not None or before["interval"] is not None) and
          (b is not None or after["interval"] is not None)):
        x = [a, a] if a is not None else before["interval"]
        y = [b, b] if b is not None else after["interval"]
        interval = [y[0]-x[1], y[1]-x[0]]
        delta = interval[0] if interval[0] == interval[1] else None
        direction = ("POSITIVE" if interval[0]>0 else "NEGATIVE" if interval[1]<0 else
                     "ZERO" if interval==[0,0] else "SIGN_UNRESOLVED")
        zero = "SOURCE_BOUNDED_EXACT_EQUAL" if interval==[0,0] else None
        status = "SOURCE_BOUNDED_DELTA_NOT_PROBABILITY"
    else:
        delta, interval, zero, direction = None, None, None, "UNKNOWN"
        status = ("CONFLICTING_PENDING" if "CONFLICT" in before["status"] or "CONFLICT" in after["status"]
                  else "UNKNOWN_PENDING")
    return {"scope_id": before["scope_id"], "subject_key": before["subject_key"],
        "indicator_id": before["indicator_id"], "unit": before["unit"],
        "reference_state_id": reference_state, "target_state_id": target_state,
        "source_epoch_sha256": before["source_epoch_sha256"],
        "before_value": a, "after_value": b, "signed_delta": delta, "delta_interval": interval,
        "status": status, "direction": direction, "zero_meaning": zero,
        "gained_option_ids": gained if a is not None and b is not None else [],
        "lost_option_ids": lost if a is not None and b is not None else [],
        "not_a_global_equilibrium_or_legal_effect": True}


def _source(model, lock, doc_ids):
    docs = sorted(set(doc_ids))
    if not set(docs) <= set(lock["source_occurrence_ids"]):
        raise AssertionError("WEIGHT_SOURCE_OUTSIDE_LOCK")
    roots = sorted({lock["source_root_by_occurrence"][d] for d in docs})
    obs = [{"observation_id": o["observation_id"], "event_date": o["event_date"],
            "source_anchor": {k:v for k,v in o["source_anchor"].items() if k!="exact"},
            "exact_text_ref":"definition.source_observations[].source_anchor.exact"}
           for o in model.get("source_observations", [])
           if o["source_anchor"]["doc_id"] in docs]
    return {"source_doc_ids": docs, "distinct_source_roots": roots,
            "original_observation_refs": obs,
            "reported_behavior_dates": sorted({o["event_date"] for o in obs if o["event_date"]}),
            "undated_observation_ids": sorted({o["observation_id"] for o in obs if not o["event_date"]}),
            "behavior_time_law_scope_ref": ("definition.behavior_time_authority_candidates"
                 if model.get("adapter") in ("DOSSIER","LIFECYCLE","EVIDENCE_FEEDBACK") else
                 "definition.component_models" if model.get("adapter")=="COMPOSITE" else "definition.edges_by_provider"),
            "behavior_time_legal_applicability_is_separate_and_not_assumed": True,
            "source_corpus_sha256": lock["corpus_sha256"]}


def _role(model, provider):
    return (model.get("actors") or {}).get(provider)


def graph(model, specs, lock):
    """Unique directed structural edges; source proof is distinct from the unit."""
    dim = {d["id"]: d for d in model["dimensions"]}
    entries, by_provider = {}, {}
    duplicates = 0
    def add(kind, source, target, indicator, unit, doc_ids, condition, ep):
        eid = _digest([model["model_id"], kind, source["id"], target["id"], indicator, unit])[:32]
        entry = {"edge_id": eid, "kind": kind, "scope_id": model["model_id"],
                 "source": source, "target": target, "indicator": indicator, "unit": unit,
                 "condition": condition, "source_binding": _source(model, lock, doc_ids),
                 "epistemic_state": ep, "declared_operand_coefficient": 1,
                 "coefficient_origin": "ONE_UNIQUE_DECLARED_INPUT_NOT_EMPIRICAL_INFLUENCE",
                 "real_world_impact_magnitude": None, "real_world_impact_status": "UNVERIFIED_MAGNITUDE",
                 "not_a_subject_strength_or_proof_weight": True}
        if eid in entries:
            if entries[eid] != entry:
                raise AssertionError("WEIGHT_DUPLICATE_EDGE_CONFLICT")
        else:
            entries[eid] = entry
        by_provider.setdefault(target["id"], []).append(eid)
    for name, spec in specs.items():
        by_provider[name] = []
        reads, deps = _unique(spec["reads"]), _unique(spec["depends_on"])
        duplicates += len(spec["reads"])-len(reads)+len(spec["depends_on"])-len(deps)
        for d in reads:
            x = dim[d]
            add("CONDITION_TO_PROVIDER", {"kind":"condition","id":d,"actor_ref":x.get("actor_ref")},
                {"kind":"provider","id":name,"actor_ref":_role(model,name)}, d,
                "DECLARED_DEPENDENCY_OPERAND", x.get("source_refs") or [],
                {"declared_condition_id":d,"allowed_initial_assignments":x["initial"],
                 "original_condition_label":x["label"]}, x["epistemic_state"])
        for upstream in deps:
            add("PROVIDER_TO_PROVIDER", {"kind":"provider","id":upstream,"actor_ref":_role(model,upstream)},
                {"kind":"provider","id":name,"actor_ref":_role(model,name)}, upstream,
                "PROVIDER_OUTPUT_REVISION", model["evidence_refs"],
                {"declared_upstream_output":upstream}, "COMPUTATIONAL_DECLARATION_NOT_REAL_WORLD_CAUSAL_PROOF")
    epoch=_digest(lock)
    edge_lists={k:_unique(v) for k,v in by_provider.items()}
    return {"scope_id": model["model_id"], "source_epoch_sha256": epoch,
            "rule_sha256": RULE_SHA256, "edges": list(entries.values()),
            "provider_edge_ids": edge_lists,
            "provider_source_weight_sha256":{k:_digest([RULE_SHA256,epoch,[entries[e] for e in v]]) for k,v in edge_lists.items()},
            "duplicate_declarations_coalesced": duplicates,
            "unmeasured_real_world_edge_count": len(entries),
            "all_real_world_magnitudes_pending": True,
            "scope_authority_and_evidence_ref": "model.definition",
            "no_empirical_weight_fabricated": True}


def provider_input(g, name, values, upstream, spec, *, edge_map=None):
    """Actual cache input uses unique declared edges AND their rule/source fingerprint."""
    inp = {d: values[d] for d in _unique(spec["reads"])}
    previous = {p: upstream[p] for p in _unique(spec["depends_on"])}
    if edge_map is None:
        edge_map = {e["edge_id"]:e for e in g["edges"]}
    edges = [edge_map[e] for e in g["provider_edge_ids"][name]]
    source_weight_sha256 = g["provider_source_weight_sha256"][name]
    operands = [{"edge_id":e["edge_id"],"unit":e["unit"],"value":inp[e["source"]["id"]]
                 if e["kind"]=="CONDITION_TO_PROVIDER" else _digest(previous[e["source"]["id"]])}
                for e in edges]
    return {"values": inp, "upstream": previous, "source_weight_sha256": source_weight_sha256,
            "declared_operand_sha256": _digest(operands), "unique_declared_operand_count": len(operands)}


def _options(outputs):
    found = {}
    for name,out in outputs.items():
        for opt in out.get("options") or []:
            oid=opt["option_id"]
            if oid in found:
                if found[oid][1]!=opt:
                    raise AssertionError("WEIGHT_SAME_OPTION_DIFFERENT_SEMANTICS")
                continue
            found[oid]=(name,opt)
    return found


def _subject_key(actor, role):
    return json.dumps([actor,role],ensure_ascii=False,separators=(",",":"))


def task_roles(model, options):
    """Stable actor/role pairs within one explored graph, including closed slots.

    A provider can serve several actors. Conversely, an actor named in an
    original document need never own a review task. Keep registrations in
    the model and count only declared task slots or actual option owners.
    """
    roles = {(o.get("actor_ref"), o["procedural_role"]) for o in options}
    for part in model.get("component_models") or [model]:
        tag = part["adapter"] + "::" if part is not model else ""
        for item in (part.get("task_windows") or []) + (part.get("role_catalog") or []):
            roles.add((item.get("actor_ref"), tag + item["procedural_role"]))
        # These adapters also declare fixed role slots before any action.
        if part.get("adapter") == "DOSSIER":
            roles.update((actor, tag + role) for role, actor in part["actors"].items())
            roles.add((None, tag + "BOTH_PARTIES"))
        elif part.get("adapter") == "DOCKET":
            roles.add((None, tag + "CONDITIONAL_DOCKET_GRAPH"))
    return roles


def state_indicators(model, g, outputs, *, roles=None):
    """One option -> one exact actor/role bucket; joint/unidentified not fabricated."""
    owners = {}
    unsupported = [name for name,out in outputs.items() if out.get("unsupported")]
    options = _options(outputs)
    if roles is None:
        roles = task_roles(model, (opt for _, opt in options.values()))
    for actor, role in roles:
        owners[_subject_key(actor,role)] = {"actor_ref":actor,"procedural_role":role,"option_ids":[],"provider_names":[],"sources":[]}
    for oid,(name,opt) in options.items():
        actor,role=opt.get("actor_ref"),opt["procedural_role"]
        row=owners.setdefault(_subject_key(actor,role),{"actor_ref":actor,"procedural_role":role,"option_ids":[],"provider_names":[],"sources":[]})
        row["option_ids"].append(oid);row["provider_names"].append(name)
        row["sources"].extend(opt.get("source_refs") or model["evidence_refs"])
    rows=[]
    for key,row in sorted(owners.items()):
        option_ids=sorted(set(row["option_ids"]))
        m=measurement(model["model_id"],g["source_epoch_sha256"],key,"conditional_task_windows",
                      "CONDITIONAL_TASK_WINDOW_COUNT",len(option_ids) if not unsupported else None,
                      status="EXACT_CONDITIONAL" if not unsupported else "UNKNOWN_PROVIDER_OUTPUT",
                      option_ids=option_ids,sources=row["sources"] or model["evidence_refs"])
        rows.append({**row,"option_ids":option_ids,"provider_names":sorted(set(row["provider_names"])),
                     "sources":sorted(set(row["sources"])),"measurement":m,
                     "self_reference_delta": compare_measurements(m,m),
                     "allocation": "JOINT_ONCE_NOT_SPLIT" if row["procedural_role"].split("::")[-1]=="BOTH_PARTIES" else
                                   "ROLE_ONLY_UNATTRIBUTED" if row["actor_ref"] is None else "EXACT_ACTOR_ROLE_ONLY",
                     "actual_social_or_legal_influence_magnitude":None})
    return {"role_indicator_rows":rows,"all_roles_conditional_not_adjudicated":True,
            "unsupported_provider_names":unsupported,
            "unique_conditional_option_count_not_strength_score":len(options)}


def transition(model,g,lock,before,after,option,propagation):
    """Actual delta of each declared input edge and exact conditional option set.

    No weights are added along paths or mixed across units. One option-set
    difference is allocated once, regardless of how many upstream edges changed.
    """
    bt={r["provider"]:r for r in before["provider_trace"]}
    at={r["provider"]:r for r in after["provider_trace"]}
    changed_by_target={}
    weights=[]
    dim_values_before, dim_values_after = before["condition_values"],after["condition_values"]
    for e in g["edges"]:
        target, source=e["target"]["id"],e["source"]["id"]
        if e["kind"]=="CONDITION_TO_PROVIDER":
            v0,v1=dim_values_before[source],dim_values_after[source]
            direction=v1-v0
            cause_changed=(before.get("active_causal_provenance",{}).get(source)!=
                           after.get("active_causal_provenance",{}).get(source))
            changed=int(v0!=v1 or cause_changed)
        else:
            v0,v1=bt[source]["output_sha256"],at[source]["output_sha256"]
            changed=int(v0!=v1);direction=None;cause_changed=False
        changed_by_target[target]=changed_by_target.get(target,0)+changed
        weights.append({"edge_id":e["edge_id"],"unit":e["unit"],
            "before_operand":v0,"after_operand":v1,"effective_dependency_weight":changed,
            "condition_assignment_signed_delta":direction,"causal_source_changed":cause_changed,
            "weight_status":"EXACT_COMPUTATIONAL_CHANGE" if changed else "MEASURED_ZERO_UNCHANGED_EDGE_RETAINED",
            "real_world_impact_magnitude":None})
    providers=[]
    for r in propagation:
        n=r["provider"];count=changed_by_target.get(n,0)
        if bool(count)!=r["inputs_changed"]:
            raise AssertionError("WEIGHT_DECLARED_INPUT_PROPAGATION_DRIFT:"+n)
        providers.append({"provider":n,"changed_unique_input_edge_count":count,
            "unit":"DECLARED_DEPENDENCY_OPERAND","same_input_reuse_permitted":not bool(count),
            "actual_output_revision":int(r["outputs_changed"]),
            "source_weight_sha256":at[n]["weight_source_sha256"],"no_path_ranking_or_pruning":True})
    # Every transition's direct effect is one delta per role/subject, not a
    # sum of path weights. An unknown actor stays null, including a joint task.
    A={x["measurement"]["subject_key"]:x for x in before["dependency_weight_indicators"]["role_indicator_rows"]}
    B={x["measurement"]["subject_key"]:x for x in after["dependency_weight_indicators"]["role_indicator_rows"]}
    allocations=[]
    for key in sorted(A.keys()|B.keys()):
        existing=A.get(key) or B[key]
        def missing(state):
            unsupported=state["dependency_weight_indicators"]["unsupported_provider_names"]
            return measurement(model["model_id"],g["source_epoch_sha256"],key,"conditional_task_windows",
                "CONDITIONAL_TASK_WINDOW_COUNT",None if unsupported else 0,
                status="UNKNOWN_PROVIDER_OUTPUT" if unsupported else "EXACT_CONDITIONAL",
                sources=model["evidence_refs"])
        x=A[key]["measurement"] if key in A else missing(before)
        y=B[key]["measurement"] if key in B else missing(after)
        delta=compare_measurements(x,y,before["state_id"],after["state_id"])
        allocations.append({"effect_edge_id":_digest([model["model_id"],option["option_id"],key,"conditional_task_windows"])[:32],
            "source":{"option_id":option["option_id"],"actor_ref":option.get("actor_ref"),
                      "procedural_role":option["procedural_role"]},
            "target":{"actor_ref":existing["actor_ref"],"procedural_role":existing["procedural_role"],
                      "subject_key":key},"typed_indicator":"conditional_task_windows",
            "conditions":option["conditions"],"effect_source_binding":_source(model,lock,option.get("source_refs") or model["evidence_refs"]),
            "signed_weight_measurement":delta,
            "allocation_rule":existing["allocation"],"real_world_impact_magnitude":None,
            "not_a_proven_causal_attribution_or_liability":True})
    action_bits=[]
    for d in _unique(option["changes"]):
        x,y=dim_values_before[d],dim_values_after[d]
        desc=next(r for r in model["dimensions"] if r["id"]==d)
        action_bits.append({"source_option_id":option["option_id"],"source_actor_ref":option.get("actor_ref"),
            "target_condition_id":d,"target_actor_ref":desc.get("actor_ref"),"conditions":option["conditions"],
            "unit":"BINARY_CONDITION_ASSIGNMENT","before_assignment":x,"after_assignment":y,
            "signed_delta":y-x,"source_binding":_source(model,lock,desc.get("source_refs") or []),
            "epistemic_state":desc["epistemic_state"],"real_world_impact_magnitude":None})
    return {"rule_sha256":RULE_SHA256,"action_to_condition_weights":action_bits,
            "declared_edge_weights":weights,"provider_dependency_change_counts":providers,
            "subject_relation_allocations":allocations,
            "measured_zero_dependency_edges_retained":sum(not w["effective_dependency_weight"] for w in weights),
            "changed_dependency_edges":sum(bool(w["effective_dependency_weight"]) for w in weights),
            "no_cross_units_or_subjects_summed":True,"no_zero_sum_assumed":True,
            "zero_is_measured_relative_not_unknown":True,
            "unknown_real_world_weights_not_assigned":True}


def cycle_checks(model):
    """Verify closed walk telescoping, never accumulate unlimited feedback."""
    by_from={}
    for e in model["transitions"]:
        by_from.setdefault(e["from_state_id"],[]).append(e)
    by_id={e["transition_id"]:e for e in model["transitions"]}
    checked=0;example=None
    for c in model["cycles"]:
        start=by_id[c["transition_id"]]; target=start["from_state_id"]
        queue=deque([(start["to_state_id"],[])])
        seen=set();trail=None
        while queue:
            node,path=queue.popleft()
            if node==target:
                trail=[start]+path;break
            if node in seen:continue
            seen.add(node)
            for e in by_from.get(node,[]):queue.append((e["to_state_id"],path+[e]))
        if trail is None:raise AssertionError("WEIGHT_CYCLE_WITHOUT_CLOSED_PATH")
        summed={};unknown=set()
        for e in trail:
            for row in e["influence_weight_trace"]["subject_relation_allocations"]:
                m=row["signed_weight_measurement"];key=(m["subject_key"],m["unit"],m["indicator_id"])
                if m["signed_delta"] is None:unknown.add(key)
                else:summed[key]=summed.get(key,0)+m["signed_delta"]
        if any(v for k,v in summed.items() if k not in unknown):
            raise AssertionError("WEIGHT_CLOSED_WALK_DOES_NOT_TELESCOPE")
        checked+=1
        if example is None or len(trail)>len(example["transition_ids"]):
            example={"transition_ids":[e["transition_id"] for e in trail],
                "known_same_metric_net_deltas":[{"subject_key":k[0],"unit":k[1],"indicator_id":k[2],"closed_walk_net_delta":v}
                    for k,v in sorted(summed.items()) if k not in unknown],
                "unknown_same_metric_not_forced_zero":[{"subject_key":k[0],"unit":k[1],"indicator_id":k[2]} for k in sorted(unknown)]}
    return {"checked_cycle_related_edges":checked,"closed_walk_example":example,
            "no_repeat_accumulation":True,"only_equal_endpoint_same_metric_compared":True}


def contract(inventory, explored, all_models, model_frontier, user_branches=None, *, route_index=None, proposition_review=None):
    """Global unique contract. Explicitly keep untyped and budget-limited rows."""
    expanded={m["model_id"] for m in explored}
    originals={b["branch_id"]:b for b in (user_branches or [])}
    if route_index is None:
        import xiantian_downstream_routes as routes
        route_index=routes.index(all_models,explored,inventory,user_branches or [],model_frontier)
    by_branch={r['branch_id']:r for r in route_index['rows']}
    if len(by_branch)!=len(inventory) or set(by_branch)!={r['branch_id'] for r in inventory}:
        raise AssertionError("WEIGHT_BRANCH_COVERAGE_DRIFT")
    unweighted=[]
    for row in inventory:
        bid=row["branch_id"];links=row["dynamic_dependency_bindings"]
        projection=by_branch[bid].get("projected_condition")
        if projection:
            from xiantian_downstream_routes import digest
            dependency=row.get("projected_dependency") or {}
            operands=route_index["material_review"]["source_operands"]
            if (digest(projection)!=dependency.get("binding_sha256")
                    or projection["source_record_sha256"]!=row["source_reference"]["source_record_sha256"]
                    or not projection["links"] or by_branch[bid]["typed_model_provider_bindings"]
                    or dependency["action_ids"]!=[l["action_id"] for l in projection["links"]]):
                raise AssertionError("WEIGHT_PROJECTION_BINDING_DRIFT")
            for link in projection["links"]:
                trace=route_index["material_review"]["traces"][link["trace_id"]]
                if (trace["model_id"] not in expanded or not trace["state_value_ids"]
                        or trace["model_id"]!=operands[link["action_id"]]["model_id"]):
                    raise AssertionError("WEIGHT_MISSING_ACTUAL_MODEL_PROJECTION")
            continue
        if not links:
            orig=originals.get(bid,{})
            unweighted.append({"branch_id":bid,"family":row["family"],"source_reference":row["source_reference"],
                "linked_original_action_ids":row["linked_original_action_ids"],
                "explicit_subject_reference_not_attribution":row["explicit_source_subject_id_not_assignment"],
                "known_condition_record_exists":bool(orig.get("conditions_and_statutory_gates")),
                "exact_context_anchor_exists":bool((orig.get("machine_context_evidence_refs") or {}).get("exact_context_hits")),
                "unlinked_reason_codes":(
                  (["NO_BOUND_ORIGINAL_ACTION"] if not row["linked_original_action_ids"] else ["NO_SOURCE_PROVED_TYPED_CROSS_SCOPE_OR_LOCAL_TRANSITION"])
                  + (["EXPLICIT_SUBJECT_REFERENCE_ABSENT_NOT_INFERRED"] if not row["explicit_source_subject_id_not_assignment"] else [])
                  + (["NO_EXPLICIT_CONDITION_RECORD"] if not orig.get("conditions_and_statutory_gates") else [])
                  + (["NO_EXACT_ORIGINAL_CONTEXT_ANCHOR"] if not (orig.get("machine_context_evidence_refs") or {}).get("exact_context_hits") else [] )
                  + (["EXACT_CASE_SCOPE_NOT_BOUND"] if not row.get("case_scope") else [])) ,
                "weight":None,"unit":None,"sign":None,
                "status":"NO_TYPED_ACTION_DEPENDENCY_ESTABLISHED_NOT_ZERO",
                "reason":by_branch[bid]["unmapped_reason"],
                "future_evidence_required":by_branch[bid]["future_evidence_required"]})
        elif not by_branch[bid]['typed_model_provider_bindings']:
            unweighted.append({"branch_id":bid,"family":row["family"],"source_reference":row["source_reference"],
                "weight":None,"unit":None,"sign":None,
                "status":"SOURCE_REVIEW_ONLY_NO_TYPED_MEASUREMENT_NOT_ZERO",
                "review_only_model_ids":by_branch[bid]["review_only_model_ids"],
                "reason":by_branch[bid]["unmapped_reason"]})
        elif not any(x["model_id"] in expanded and x["expanded_state_count"]
                     for x in by_branch[bid]["typed_model_provider_bindings"]):
            unweighted.append({"branch_id":bid,"source_reference":row["source_reference"],
                "weight":None,"unit":None,"sign":None,"status":"TYPED_SCOPE_MODEL_BUDGET_NOT_EXPANDED_NOT_ZERO"})
    counted=route_index['status_counts'].get('EXACT_TYPED_CONDITIONAL_REVIEW_CALCULATED',0)
    if counted+len(unweighted)!=len(inventory):
        raise AssertionError("WEIGHT_BRANCH_MEASURED_UNKNOWN_OVERLAP")
    summaries=[]
    for m in explored:
        g=m["dependency_weight_graph"];edges=[e["influence_weight_trace"] for e in m["transitions"]]
        summaries.append({"model_id":m["model_id"],"scope":m["scope"],
            "registered_directed_computational_edges":len(g["edges"]),
            "unique_declared_input_edges_only":True,
            "real_world_numeric_influence_edges":0,"real_world_magnitude_pending":g["unmeasured_real_world_edge_count"],
            "zero_unchanged_edge_measurements":sum(e["measured_zero_dependency_edges_retained"] for e in edges),
            "changed_edge_measurements":sum(e["changed_dependency_edges"] for e in edges),
            "signed_conditional_allocations":sum(len(e["subject_relation_allocations"]) for e in edges),
            "cycle_conservation":cycle_checks(m)})
    return {"contract_id":CONTRACT_ID,"policy":deepcopy(POLICY),"rule_sha256":RULE_SHA256,
            "proposition_review":proposition_review or {"by_action":{}, "actions_by_document":{}, "rules":{}},
            "units":deepcopy(UNITS),"allocation_and_dependency_rules":deepcopy(RULES),
            "legacy_weight_compartments":deepcopy(LEGACY_WEIGHT_COMPARTMENTS),
            "unweighted_branch_inventory":unweighted,"model_summaries":summaries,
            "branch_measurement_coverage":{
                "status_counts":dict(route_index["status_counts"]),
                "original_branch_count":len(inventory),"calculated_branch_count":counted,
                "without_calculated_condition_count":len(unweighted),
                "projected_material_branch_count":sum("projected_condition" in r for r in by_branch.values()),
                "shared_trace_count_not_added_as_independent_weight":len(route_index.get("material_review",{}).get("traces",{})),
                "measurements_are_per_model_and_transition_only":True,
                "unexpanded_and_review_only_branches_have_no_numeric_weight":True},
            "unexpanded_model_ids":[m["model_id"] for m in model_frontier],
            "real_world_influence_coefficient_source":None,
            "empirical_real_world_coefficients_supplied":False,
            "user_rule_alternatives_not_selected":[
                {"method":"keep signed/symbolic/unknown where no numeric source","available_now":True},
                {"method":"source-verified quantities on same scale with explicit range and time","requires_new_source_and_same_scale":True},
                {"method":"user-specified explicit allocation convention for a stated unit/scope","requires_user_decision_and_source_bounds":True}],
            "all_original_branches_preserved_even_when_weight_unknown":True,
            "not_an_aggregate_social_strength_score":True}
