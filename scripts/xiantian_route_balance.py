"""Analyze balance of the actual finite Xiantian conditional graph.

This is a read-only graph analysis, not a simulator, scheduler, adjudicator or
social equilibrium model. The exact state identity (including active causal
history), transition identities, weighted role indicators and explicit frontier
are inputs. Zero for one measured indicator is not zero activity, convergence,
actual legal finality, absence of rights, or global equilibrium.
"""
from collections import defaultdict, deque

CONTRACT_ID = "JWZ_XIANTIAN_ROUTE_BALANCE_V1"


def _metric_key(m):
    return tuple(m.get(k) for k in ("scope_id", "source_epoch_sha256",
                                     "subject_key", "indicator_id", "unit"))


def _metric_ref(key):
    return dict(zip(("scope_id", "source_epoch_sha256", "subject_key",
                     "indicator_id", "unit"), key))


def _metric_rows(edge):
    out = {}
    alloc = (edge.get("influence_weight_trace") or {}).get("subject_relation_allocations") or []
    for row in alloc:
        m = row["signed_weight_measurement"]
        key = _metric_key(m)
        if key in out:
            raise AssertionError("XIANTIAN_BALANCE_DUPLICATE_SAME_METRIC_ALLOCATION")
        out[key] = m
    return out


def _options(state):
    result = {}
    for provider, out in (state.get("provider_outputs") or {}).items():
        for option in out.get("options") or []:
            oid = option["option_id"]
            if oid in result:
                raise AssertionError("XIANTIAN_BALANCE_DUPLICATE_OPTION_ID")
            result[oid] = (provider, option)
    return result


def _restart_switches(model):
    """Typed task-window reopening switches, never inferred from option names."""
    parts=model.get("component_models") or [model]
    switches=[]
    for part in parts:
        tag=part.get("adapter")
        prefix=(tag+"::") if parts != [model] else ""
        ids={d["id"] for d in part.get("dimensions",[])}
        for w in part.get("task_windows") or []:
            d=w.get("dimension")
            if d in ids:
                switches.append({prefix+d:(0,1)})
        if {"ROUND_CLOSED","REQUEST_OPEN"} <= ids:
            switches.append({prefix+"ROUND_CLOSED":(1,0),prefix+"REQUEST_OPEN":(0,1)})
        if tag == "EVIDENCE_FEEDBACK" and "PROCEDURE_GATE_REVIEWED" in ids:
            # A checked counter-record can re-open procedural review. This is
            # the task bit only, never a change to an actual court decision.
            switches.append({prefix+"PROCEDURE_GATE_REVIEWED":(1,0)})
    return switches


def _reopens(state, option, switches):
    values=state["condition_values"]
    changes=option.get("changes") or {}
    return any(all(values.get(d)==before and changes.get(d)==after
                   for d,(before,after) in switch.items()) for switch in switches)


def _components(nodes, by_from, edges):
    """Deterministic iterative Kosaraju; safe on deep graphs."""
    adjacency = {n: [] for n in nodes}
    reverse = {n: [] for n in nodes}
    for edge in edges:
        a, b = edge["from_state_id"], edge["to_state_id"]
        adjacency[a].append(b)
        reverse[b].append(a)
    for graph in (adjacency, reverse):
        for n in graph:
            graph[n] = list(dict.fromkeys(graph[n]))
    seen, order = set(), []
    for n in nodes:
        if n in seen:
            continue
        seen.add(n)
        stack = [(n, 0)]
        while stack:
            p, i = stack[-1]
            if i == len(adjacency[p]):
                order.append(p)
                stack.pop()
                continue
            q = adjacency[p][i]
            stack[-1] = (p, i+1)
            if q not in seen:
                seen.add(q)
                stack.append((q, 0))
    seen, components = set(), []
    node_order = {n: i for i, n in enumerate(nodes)}
    for n in reversed(order):
        if n in seen:
            continue
        seen.add(n)
        stack, group = [n], []
        while stack:
            p = stack.pop()
            group.append(p)
            for q in reversed(reverse[p]):
                if q not in seen:
                    seen.add(q)
                    stack.append(q)
        components.append(sorted(group, key=node_order.__getitem__))
    return sorted(components, key=lambda group: node_order[group[0]])


def _closed_walk(group, inside, by_from):
    """One explicit finite cycle witness per cyclic SCC, no path enumeration."""
    members = set(group)
    # Prefer a non-self edge if one exists, to display actual movement.
    first = next((e for e in inside if e["from_state_id"] != e["to_state_id"]),
                 inside[0] if inside else None)
    if first is None:
        return []
    goal, start = first["from_state_id"], first["to_state_id"]
    queue, back = deque([start]), {start: None}
    while queue and goal not in back:
        n = queue.popleft()
        for edge in by_from.get(n, []):
            dest = edge["to_state_id"]
            if dest in members and dest not in back:
                back[dest] = edge
                queue.append(dest)
    if goal not in back:
        raise AssertionError("XIANTIAN_BALANCE_CYCLE_WITHOUT_PATH")
    trail = []
    n = goal
    while n != start:
        e = back[n]
        trail.append(e)
        n = e["from_state_id"]
    return [first]+list(reversed(trail))


def _closed_walk_measurements(trail):
    rows = [_metric_rows(e) for e in trail]
    keys = sorted(set().union(*(set(x) for x in rows)), key=str)
    known, unknown = [], []
    for key in keys:
        values = [x.get(key) for x in rows]
        if any(m is None or m.get("signed_delta") is None for m in values):
            unknown.append(_metric_ref(key))
            continue
        # All rows must use the exact same unit, subject, scope and source
        # epoch. An absent row is not silently assigned zero.
        for left, right in zip(values, values[1:] + values[:1]):
            if left.get("after_value") != right.get("before_value"):
                raise AssertionError("XIANTIAN_BALANCE_CLOSED_METRIC_ENDPOINT_DRIFT")
        net = sum(m["signed_delta"] for m in values)
        if net != 0:
            raise AssertionError("XIANTIAN_BALANCE_CLOSED_METRIC_NOT_TELESCOPING")
        known.append({**_metric_ref(key), "closed_walk_net_delta": net})
    return known, unknown


def branch_responses(explored, route_index):
    """Join conditional changes back to the exact model and transition.

    Material projections are shared by many branches. Keep their inverse
    index once, and never sum role deltas over projections or branches.
    """
    traces = route_index["material_review"]["traces"]
    by_model = defaultdict(lambda: defaultdict(set))
    for row in route_index["rows"]:
        for link in row.get("projected_condition", {}).get("links", []):
            tid = link["trace_id"]
            by_model[traces[tid]["model_id"]][tid].add(row["branch_id"])
    results = {}
    for m in explored:
        mid = m["model_id"]
        links = by_model[mid]
        changed = defaultdict(list)
        for tid in sorted(links):
            trace = traces[tid]
            for eid, delta_id in trace["transition_delta_ids"].items():
                if trace["role_deltas"][delta_id]:
                    changed[eid].append(tid)
        classes = {r["transition_id"]: r for r in m["dynamic_balance_detection"]["transition_classifications"]}
        response = {}
        for edge in m["transitions"]:
            eid = edge["transition_id"]
            local = classes[eid]
            direct = sorted(d["branch_id"] for d in edge["downstream_review_changes"]
                            if d["conditional_effect_changed"])
            projected = changed.get(eid, [])
            if not direct and not projected:
                continue
            affected = set(direct)
            for tid in projected:
                affected.update(links[tid])
            response[eid] = {
                "direct_branch_ids": direct,
                "projected_trace_ids": projected,
                "distinct_affected_branch_count": len(affected),
                "reopens_conditional_review": local["conditional_restart_or_reopen_transition"],
                "all_role_counts_unchanged": (
                    None if local["local_metric_classification"] == "UNKNOWN_OR_PARTIAL_LOCAL_METRIC_CHANGE"
                    else not (local["positive_metric_keys"] or local["negative_metric_keys"])),
            }
        results[mid] = {
            "projected_branches_by_trace": {tid: sorted(bids) for tid, bids in sorted(links.items())},
            "branch_response_by_transition": response,
            "observed_conditional_changes_only_not_independent_weights": True,
        }
    return results


def analyze(model, states, edges, frontier, cycles):
    """Classify actual finite graph without asserting a decision or legal end."""
    state_map = {s["state_id"]: s for s in states}
    edge_map = {e["transition_id"]: e for e in edges}
    if len(state_map) != len(states) or len(edge_map) != len(edges):
        raise AssertionError("XIANTIAN_BALANCE_DUPLICATE_GRAPH_ID")
    # Identity is not integer code: different active causes may share bits.
    identity = {(s["code"], s.get("active_causal_provenance_sha256")) for s in states}
    if len(identity) != len(states):
        raise AssertionError("XIANTIAN_BALANCE_DUPLICATE_STATE_CAUSAL_IDENTITY")
    epoch_set = {s.get("source_root_namespace_sha256") for s in states}
    model_set = {s.get("typed_model_sha256") for s in states}
    if len(epoch_set) > 1 or len(model_set) > 1:
        raise AssertionError("XIANTIAN_BALANCE_MIXED_SCOPE_OR_SOURCE_EPOCH")
    epoch, typed = next(iter(epoch_set), None), next(iter(model_set), None)
    by_from = defaultdict(list)
    refs_by_from = defaultdict(list)
    initial_frontier = []
    for e in edges:
        a, b = e["from_state_id"], e["to_state_id"]
        if a not in state_map or b not in state_map:
            raise AssertionError("XIANTIAN_BALANCE_EDGE_ENDPOINT_OUTSIDE_GRAPH")
        by_from[a].append(e)
    for i, f in enumerate(frontier):
        if "from_state_id" in f:
            if f["from_state_id"] not in state_map:
                raise AssertionError("XIANTIAN_BALANCE_FRONTIER_ENDPOINT_OUTSIDE_GRAPH")
            refs_by_from[f["from_state_id"]].append(i)
        else:
            initial_frontier.append(i)
    assumptions = [d["id"] for d in model.get("dimensions",[])
                   if len(d.get("initial") or [])>1 or
                   any(word in (d.get("epistemic_state") or "") for word in
                       ("UNKNOWN","CONFLICT","UNVERIFIED","PENDING"))]
    opts = {sid:_options(s) for sid,s in state_map.items()}
    state_classes, state_class_map = [], {}
    restart_switches=_restart_switches(model)
    for sid,s in state_map.items():
        local_options = opts[sid]
        outgoing = by_from[sid]
        frefs = refs_by_from[sid]
        edge_opts = {e["option_id"] for e in outgoing}
        frontier_opts = {frontier[i].get("option_id") for i in frefs}
        if (edge_opts|frontier_opts)-set(local_options):
            raise AssertionError("XIANTIAN_BALANCE_EDGE_OR_FRONTIER_OPTION_NOT_AT_SOURCE")
        unexplained = sorted(set(local_options)-edge_opts-frontier_opts)
        unsupported = sorted({n for n,p in (s.get("provider_outputs") or {}).items()
                              if p.get("unsupported")} |
                             set((s.get("dependency_weight_indicators") or {}).get("unsupported_provider_names") or []))
        if frefs or unexplained:
            status = "OUTGOING_UNEXPANDED_OR_UNACCOUNTED_CONDITIONAL_ACTIONS"
        elif unsupported:
            status = "UNSUPPORTED_PROVIDER_OUTPUT_BALANCE_UNKNOWN"
        elif local_options:
            status = "ACTIVE_CONDITIONAL_TASK_OPTIONS"
        else:
            status = "NO_COMPUTED_TASK_OPTION_IN_THIS_CONDITIONAL_STATE"
        # Measured availability at this exact conditional state is distinct
        # from measured change along an edge. A null count is never zero.
        role_values={"known_zero_role_window_subject_keys":[],"known_nonzero_role_window_subject_keys":[],
                     "unknown_role_window_subject_keys":[]}
        role_seen=set()
        for role in (s.get("dependency_weight_indicators") or {}).get("role_indicator_rows",[]):
            m=role["measurement"];key=m["subject_key"];value=m["value"]
            if key in role_seen or m["unit"]!="CONDITIONAL_TASK_WINDOW_COUNT" or m["scope_id"]!=model["model_id"] or m["source_epoch_sha256"]!=epoch:
                raise AssertionError("XIANTIAN_BALANCE_STATE_ROLE_WINDOW_SCOPE_OR_UNIT_DRIFT")
            role_seen.add(key)
            if value is not None and value!=len(m["option_ids"]):
                raise AssertionError("XIANTIAN_BALANCE_STATE_ROLE_WINDOW_COUNT_DRIFT")
            role_values["unknown_role_window_subject_keys" if value is None else
                        "known_zero_role_window_subject_keys" if value==0 else
                        "known_nonzero_role_window_subject_keys"].append(key)
        role_values={k:sorted(v) for k,v in role_values.items()}
        row={"state_id":sid,"condition_code":s["code"],
             "role_window_measurement_refs":role_values,
             "role_window_lookup":"state.dependency_weight_indicators.role_indicator_rows",
             "zero_available_conditional_windows_not_zero_delta_or_legal_extinction":True,
             "active_causal_provenance_sha256":s.get("active_causal_provenance_sha256"),
             "status":status,"option_ids":sorted(local_options),
             "outgoing_transition_ids":[e["transition_id"] for e in outgoing],
             "outgoing_frontier_refs":frefs,"unaccounted_option_ids":unexplained,
             "unsupported_provider_names":unsupported,
             "unresolved_condition_ids":list(assumptions),
             "active_hypothetical_cause_dimension_ids":sorted((s.get("active_causal_provenance") or {}).keys()),
             "conditional_restart_or_reopen_option_ids":sorted(o for o,(_,opt) in local_options.items() if _reopens(s,opt,restart_switches)),
             "actual_legal_option_exhaustion_or_right_loss_proved":False}
        state_classes.append(row);state_class_map[sid]=row
    transition_classes, trans_class_map = [], {}
    for e in edges:
        a,b=e["from_state_id"],e["to_state_id"]
        before,after=state_map[a],state_map[b]
        aopts,bopts=opts[a],opts[b]
        gained,lost=sorted(bopts.keys()-aopts.keys()),sorted(aopts.keys()-bopts.keys())
        changed_opts=sorted(o for o in aopts.keys()&bopts.keys() if aopts[o]!=bopts[o])
        bits=sorted(d for d in before["condition_values"] if before["condition_values"][d]!=after["condition_values"][d])
        if set(bits)!=set(e.get("changed_dimension_ids") or []):
            raise AssertionError("XIANTIAN_BALANCE_CHANGED_BIT_TRACE_DRIFT")
        ac=before.get("active_causal_provenance") or {}
        bc=after.get("active_causal_provenance") or {}
        cause_changes=sorted(d for d in ac.keys()|bc.keys() if ac.get(d)!=bc.get(d))
        input_changes=sorted(p["provider"] for p in (e.get("provider_propagation") or []) if p.get("inputs_changed"))
        output_changes=sorted(p["provider"] for p in (e.get("provider_propagation") or []) if p.get("outputs_changed"))
        metrics=_metric_rows(e)
        zero, positive, negative, unknown, replacement = [],[],[],[],[]
        for key,m in sorted(metrics.items(),key=lambda x:str(x[0])):
            if (m.get("scope_id")!=model["model_id"] or
                m.get("source_epoch_sha256")!=epoch or
                m.get("reference_state_id")!=a or m.get("target_state_id")!=b):
                raise AssertionError("XIANTIAN_BALANCE_MEASUREMENT_SCOPE_OR_ENDPOINT_DRIFT")
            ref=_metric_ref(key)
            delta=m.get("signed_delta")
            target=(unknown if delta is None else zero if delta==0 else positive if delta>0 else negative)
            target.append(ref)
            if delta==0 and (m.get("gained_option_ids") or m.get("lost_option_ids")):
                replacement.append(ref)
        activity=bool(bits or cause_changes or input_changes or output_changes or gained or lost or changed_opts)
        if unknown or not metrics:
            cls="UNKNOWN_OR_PARTIAL_LOCAL_METRIC_CHANGE"
        elif not positive and not negative:
            cls=("ALL_KNOWN_LOCAL_METRIC_DELTAS_ZERO_WITH_STRUCTURAL_CHANGE" if activity else
                 "ALL_KNOWN_LOCAL_METRIC_DELTAS_ZERO_WITHOUT_STRUCTURAL_CHANGE")
        else:
            cls="NONZERO_LOCAL_METRIC_CHANGE"
        row={"transition_id":e["transition_id"],"from_state_id":a,"to_state_id":b,
             "source_option_id":e["option_id"],"local_metric_classification":cls,
             "zero_metric_keys":zero,"positive_metric_keys":positive,"negative_metric_keys":negative,
             "unknown_metric_keys":unknown,"equal_count_replacement_metric_keys":replacement,
             "structural_change":activity,"changed_condition_ids":bits,
             "active_cause_changed":bool(cause_changes),"changed_active_cause_dimension_ids":cause_changes,
             "changed_provider_inputs":input_changes,"changed_provider_outputs":output_changes,
             "gained_option_ids":gained,"lost_option_ids":lost,"changed_option_ids":changed_opts,
             "same_exact_state_action_loop":a==b,
             "conditional_restart_or_reopen_transition":_reopens(before,aopts[e["option_id"]][1],restart_switches),
             "action_exists_even_if_measured_local_change_zero":True,
             "actual_legal_or_social_equilibrium_proved":False}
        transition_classes.append(row);trans_class_map[e["transition_id"]]=row

    groups=_components(list(state_map),by_from,edges)
    cyclic_ids=set()
    components=[]
    for i,group in enumerate(groups):
        members=set(group)
        outgoing=[e for n in group for e in by_from[n]]
        inside=[e for e in outgoing if e["to_state_id"] in members]
        exits=[e for e in outgoing if e["to_state_id"] not in members]
        frefs=[f for n in group for f in refs_by_from[n]]
        unresolved=[n for n in group if state_class_map[n]["unaccounted_option_ids"] or
                    state_class_map[n]["unsupported_provider_names"]]
        cyclic=bool(inside) and (len(group)>1 or any(e["from_state_id"]==e["to_state_id"] for e in inside))
        witness=None
        if cyclic:
            cyclic_ids.update(e["transition_id"] for e in inside)
            trail=_closed_walk(group,inside,by_from)
            known,unknown=_closed_walk_measurements(trail)
            witness={"transition_ids":[e["transition_id"] for e in trail],
                     "state_ids":[trail[0]["from_state_id"]]+[e["to_state_id"] for e in trail],
                     "known_same_metric_net_deltas":known,
                     "unknown_same_metrics_not_forced_zero":unknown,
                     "structurally_active_transition_ids":[e["transition_id"] for e in trail if trans_class_map[e["transition_id"]]["structural_change"]],
                     "activity_persists_despite_known_metric_telescoping":True,
                     "structural_evolution_present":any(trans_class_map[e["transition_id"]]["structural_change"] for e in trail)}
        if frefs or unresolved:
            cls="OUTGOING_OR_PROVIDER_FRONTIER_UNKNOWN_NOT_CLOSED"
        elif exits:
            cls="FINITE_EXPLORED_COMPONENT_WITH_EXIT_OPTIONS"
        elif cyclic:
            cls="CLOSED_ACTIVE_CONDITIONAL_COMPONENT_NOT_EQUILIBRIUM"
        else:
            cls="CONDITIONAL_NO_COMPUTED_OPTION_SINK_NOT_LEGAL_FINALITY"
        components.append({"component_id":"SCC:"+str(i),"state_ids":group,
                           "internal_transition_ids":[e["transition_id"] for e in inside],
                           "exit_transition_ids":[e["transition_id"] for e in exits],
                           "outgoing_frontier_refs":frefs,"unresolved_provider_or_option_state_ids":unresolved,
                           "cyclic":cyclic,"conditional_closure_status":cls,"closed_walk_witness":witness,
                           "conditional_closure_proves_actual_equilibrium":False})
    expected_ids={c["transition_id"] for c in cycles}
    if cyclic_ids!=expected_ids:
        raise AssertionError("XIANTIAN_BALANCE_SCC_AND_RECORDED_CYCLE_INVENTORY_DRIFT")
    pending_restarts = [
        i for i, f in enumerate(frontier)
        if "from_state_id" in f and f.get("option_id") in
        state_class_map[f["from_state_id"]]["conditional_restart_or_reopen_option_ids"]]
    # Initial prefixes not generated yet do not block a *local* closure
    # supported by actual complete outgoing edges, but do block scope coverage.
    pending=bool(frontier or any(r["unaccounted_option_ids"] or r["unsupported_provider_names"] for r in state_classes))
    missing_scope=not bool((model.get("scope") or {}).get("case_id") and model.get("evidence_refs"))
    graph_status=("UNRESOLVED_SOURCE_SCOPE_OR_NO_STATES" if missing_scope or not states else
                  "FINITE_CONDITIONAL_GRAPH_INCOMPLETE" if pending else
                  "FINITE_CONDITIONAL_GRAPH_ACTIVE_CYCLES_PRESENT" if cyclic_ids else
                  "FINITE_CONDITIONAL_GRAPH_NO_EXPLORED_CYCLES")
    return {"contract_id":CONTRACT_ID,"scope_id":model["model_id"],"scope":model.get("scope",{}),
            "source_epoch_sha256":epoch,"typed_model_sha256":typed,
            "policy":{"decision_owner":"USER","selected_branch_id":None,"user_judgment":None,
                      "no_global_or_legal_balance_proven":True,
                      "no_automatic_action_or_legal_finding":True,
                      "unknown_is_not_zero":True,"no_cross_subject_scope_or_unit_aggregation":True,
                      "no_social_strength_or_probability":True,
                      "same_metric_zero_is_not_structural_or_legal_equilibrium":True},
            "coverage":{"state_count":len(states),"transition_count":len(edges),
                        "frontier_count":len(frontier),"initial_frontier_refs":initial_frontier,
                        "outgoing_frontier_count":len(frontier)-len(initial_frontier),
                        "recorded_cyclic_transition_count":len(cyclic_ids),
                        "unresolved_source_scope":missing_scope,
                        "assumption_or_unresolved_dimension_ids":assumptions,
                        "all_declared_initial_real_world_conditions_proved":False},
            "transition_classifications":transition_classes,"state_classifications":state_classes,
            "strongly_connected_components":components,
            "conditional_graph_classification":{"finite_graph_scope_status":graph_status,
                "conditional_coverage_complete":bool(states) and not pending and not missing_scope,
                "active_state_ids":[r["state_id"] for r in state_classes if r["option_ids"]],
                "remaining_unexpanded_or_unknown_state_ids":[r["state_id"] for r in state_classes
                    if r["outgoing_frontier_refs"] or r["unaccounted_option_ids"] or r["unsupported_provider_names"]],
                "local_closed_active_component_ids":[c["component_id"] for c in components
                    if c["conditional_closure_status"]=="CLOSED_ACTIVE_CONDITIONAL_COMPONENT_NOT_EQUILIBRIUM"],
                "local_no_option_sink_component_ids":[c["component_id"] for c in components
                    if c["conditional_closure_status"]=="CONDITIONAL_NO_COMPUTED_OPTION_SINK_NOT_LEGAL_FINALITY"],
                "has_cyclic_activity":bool(cyclic_ids),
                "conditional_restart_or_reopen_state_ids":[r["state_id"] for r in state_classes if r["conditional_restart_or_reopen_option_ids"]],
                "conditional_restart_or_reopen_transition_ids":[r["transition_id"] for r in transition_classes if r["conditional_restart_or_reopen_transition"]],
                "conditional_restart_or_reopen_transition_count":sum(r["conditional_restart_or_reopen_transition"] for r in transition_classes),
                "conditional_restart_or_reopen_frontier_refs":pending_restarts,
                "active_state_count":sum(bool(r["option_ids"]) for r in state_classes),
                "no_computed_option_state_count":sum(not r["option_ids"] and
                    not r["unsupported_provider_names"] and not r["outgoing_frontier_refs"] and
                    not r["unaccounted_option_ids"] for r in state_classes),
                "outgoing_or_unsupported_state_count":sum(bool(r["outgoing_frontier_refs"] or
                    r["unaccounted_option_ids"] or r["unsupported_provider_names"]) for r in state_classes),
                "structurally_changed_transition_count":sum(r["structural_change"] for r in transition_classes),
                "known_zero_with_structural_change_transition_count":sum(
                    r["local_metric_classification"]=="ALL_KNOWN_LOCAL_METRIC_DELTAS_ZERO_WITH_STRUCTURAL_CHANGE"
                    for r in transition_classes),
                "known_zero_without_structural_change_transition_count":sum(
                    r["local_metric_classification"]=="ALL_KNOWN_LOCAL_METRIC_DELTAS_ZERO_WITHOUT_STRUCTURAL_CHANGE"
                    for r in transition_classes),
                "nonzero_local_metric_transition_count":sum(
                    r["local_metric_classification"]=="NONZERO_LOCAL_METRIC_CHANGE" for r in transition_classes),
                "unknown_or_partial_local_metric_transition_count":sum(
                    r["local_metric_classification"]=="UNKNOWN_OR_PARTIAL_LOCAL_METRIC_CHANGE" for r in transition_classes),
                "equal_count_replacement_transition_count":sum(bool(r["equal_count_replacement_metric_keys"]) for r in transition_classes),
                "closed_active_component_count":sum(c["conditional_closure_status"]=="CLOSED_ACTIVE_CONDITIONAL_COMPONENT_NOT_EQUILIBRIUM" for c in components),
                "no_computed_option_sink_component_count":sum(c["conditional_closure_status"]=="CONDITIONAL_NO_COMPUTED_OPTION_SINK_NOT_LEGAL_FINALITY" for c in components),
                "all_paths_converge_proved":False,
                "global_or_real_world_balance_proven":False,
                "other_scopes_and_unmapped_original_branches_not_evaluated_here":True}}
