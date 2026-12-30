"""Recompute conditional transitions and material checks on a validated engine result."""
from collections import Counter, defaultdict

import actor_perspective as perspective
import xiantian_branch_operands as ops
import xiantian_conductor as runner
import xiantian_dependency_weights as weights
import xiantian_downstream_routes as routes


def need(condition, message):
    if not condition:
        raise ValueError(message)


def keyed(rows, field):
    result = {r[field]: r for r in rows}
    need(len(result) == len(rows), "duplicate " + field)
    return result


def changes(model, lock):
    definition = model["definition"]
    spec = definition["providers"]
    expanded = dict(spec, EXISTING_PATH_REVIEW=dict(reads=[], depends_on=list(spec)))
    graph = weights.graph(definition, expanded, lock)
    need(model["model_id"] == definition["model_id"] and graph == model["dependency_weight_graph"],
         "edge graph mismatch")
    pin = runner.digest(definition)
    need(pin == model["typed_model_sha256"], "definition mismatch")
    states = keyed(model["states"], "state_id")
    bindings = keyed(definition.get("downstream_route_bindings", []), "branch_id")
    epoch = runner.digest(lock)
    options = {k: runner._options(s["provider_outputs"]) for k, s in states.items()}
    roles = weights.task_roles(definition, (opt for group in options.values() for opt in group.values()))
    for state in states.values():
        cause = runner.digest(state["active_causal_provenance"])
        expected_id = runner.digest([epoch, pin, graph["rule_sha256"], state["code"], cause])[:32]
        need(state["source_root_namespace_sha256"] == epoch and state["state_id"] == expected_id
             and state["active_causal_provenance_sha256"] == cause, "state epoch mismatch")
        indicators = weights.state_indicators(definition, graph, state["provider_outputs"], roles=roles)
        need(indicators == state["dependency_weight_indicators"], "indicator mismatch")
        expected = routes.calculate(definition, state["provider_outputs"], state["active_causal_provenance"], epoch)
        need(expected == state["downstream_condition_reviews"], "unverified conditional state")
        need(state["typed_model_sha256"] == pin and state["source_corpus_sha256"] == lock["corpus_sha256"],
             "source epoch mismatch")
        reviews = keyed(state["downstream_condition_reviews"], "branch_id")
        need(reviews.keys() == bindings.keys(), "incomplete branch states")
        for k, v in reviews.items():
            need(v["exact_binding_sha256"] == routes.digest(bindings[k]), "changed binding")
    for key, edge in keyed(model["transitions"], "transition_id").items():
        before, after = states[edge["from_state_id"]], states[edge["to_state_id"]]
        option = options[before["state_id"]][edge["option_id"]]
        need(edge["option_sha256"] == runner.digest(option) and edge["changes"] == option["changes"]
             and {**before["condition_values"], **option["changes"]} == after["condition_values"]
             and edge["conditions"] == option["conditions"] and edge["actor_ref"] == option.get("actor_ref")
             and edge["procedural_role"] == option["procedural_role"], "invalid transition input")
        signed = weights.transition(definition, graph, lock, before, after, option, edge["provider_propagation"])
        if definition["adapter"] == "PERSPECTIVE":
            signed["actor_context_task_change"] = perspective.task_delta(definition, epoch, before, after)
        need(signed == edge["influence_weight_trace"], "signed trace mismatch")
        prior, current = before["downstream_condition_reviews"], after["downstream_condition_reviews"]
        recomputed = routes.changes(prior, current)
        need(edge["downstream_review_changes"] == recomputed, "conditional change mismatch")
        for change in recomputed:
            if change["conditional_effect_changed"]:
                yield change["branch_id"], dict(model_id=model["model_id"], transition_id=key, **change)


def verify_projections(models, material):
    for tid, trace in material["traces"].items():
        kind = trace["observation_kind"]
        prefix = ""
        if kind in ops.OBSERVATION_OPTIONS:
            prefix = trace["provider_names"][0].removesuffix("REQUESTER")
        expected = ops._project(models[trace["model_id"]], prefix, kind, trace["include_procedure_review"])
        need(expected == trace and routes.digest(trace) == tid, "material trace mismatch")


def replay(result):
    terminal = result["claimant_terminal_delivery"]
    native = terminal["xiantian_dynamic_conduction"]
    index = native["downstream_route_delivery_index"]
    origins = dict(result=result, terminal=terminal)
    lock = runner._source_lock(result, terminal)
    need(lock == native["source_lock"], "source lock mismatch")
    branches = keyed(terminal["user_decision_delivery"]["branches"], "branch_id")
    inventory = keyed(native["branch_inventory"], "branch_id")
    delivery = keyed(index["rows"], "branch_id")
    need(branches.keys() == inventory.keys() == delivery.keys(), "missing branch")
    models = keyed(native["models"], "model_id")
    actual = defaultdict(list)
    for model in models.values():
        for key, change in changes(model, lock):
            actual[key].append(change)
    need(actual.keys() <= branches.keys(), "unregistered transition")
    material = index["material_review"]
    verify_projections(models, material)
    actions = keyed(result["origin_master_action_ledger"]["actions"], "action_id")

    anchors = ops._anchors([m["definition"] for m in models.values()], actions, lock)
    owners = defaultdict(list)
    for aid, action in actions.items():
        for group in ops._paths(action).values():
            for path in group:
                owners[path].append(aid)
    output = []
    for key, branch in branches.items():
        inv, row = inventory[key], delivery[key]
        ref = branch["source_reference"]
        need(branch["family"] == inv["family"] and ref == inv["source_reference"] == row["source_reference"],
             "branch scope mismatch")
        original = routes.get(origins[ref["origin"]], ref["path"])
        pin = ref["source_record_sha256"]
        need(original is not None and routes.digest(original) == pin, "branch source mismatch")
        links = []
        checked = None
        projected = row.get("projected_condition")
        need(bool(projected) == bool(inv.get("projected_dependency")), "missing projection")
        if projected:
            proof = inv["projected_dependency"]
            need(projected["scope"] == "MATERIAL_REVIEW_ONLY" and projected["source_record_sha256"] == pin
                 and proof["binding_sha256"] == routes.digest(projected), "projection binding mismatch")
            need(proof["action_ids"] == [link["action_id"] for link in projected["links"]]
                 and proof["model_ids"] == projected["model_ids"], "changed projection scope")
            tasks = ops._tasks(branch["family"], original, projected["method"], projected["links"],
                               material["source_operands"])
            need(tasks == projected["review_tasks"], "changed proof tasks")
            aids, method = ops._decode(branch["family"], original, actions, {}, {}, owners)
            if (aids and method == projected["method"] and aids == [link["action_id"] for link in projected["links"]]
                    and method not in ("ROOT_PROFILE_REVIEW", "DECLARED_WRITTEN_ROLE")):
                checked = dict(method=method, binding=proof["binding_sha256"], tasks=tasks)
            for link in projected["links"]:
                aid = link["action_id"]
                source = material["source_operands"][aid]
                trace = material["traces"][link["trace_id"]]
                need(aid in proof["action_ids"] and trace["model_id"] == source["model_id"] in proof["model_ids"]
                     and all(source[k] == actions[aid][k] for k in
                             ("case_id", "actor_ids", "source_root", "occurred_at", "source_record_digest")),
                     "operand scope mismatch")
                need(len(anchors.get(aid, [])) == 1, "ambiguous action source")
                mid, prefix, kind, reports = anchors[aid][0]
                need(mid == source["model_id"] and kind == source["observation_kind"] == trace["observation_kind"]
                     and source["reports"] == reports and trace["provider_names"][0].startswith(prefix),
                     "unverified report binding")
                links.append(dict(**link, changed=trace["changed_transition_count"]))
        status = ("CONDITIONAL_CHANGE" if actual[key] else "MATERIAL_ONLY" if any(x["changed"] for x in links)
                  else "BOUND_NO_CHANGE" if row["typed_model_provider_bindings"] or links else "UNKNOWN")
        output.append(dict(id=key, family=branch["family"], source=ref, status=status, material=links,
                           changes=actual[key], missing=row["future_evidence_required"],
                           unmapped_reason=row["unmapped_reason"], exact_task=checked))
    stats = Counter(b["status"] for b in output)
    return dict(status="REPLAYED", source_lock=lock, branches=output, counts=dict(stats),
                families=len({b["family"] for b in output}),
                changed_families=len({b["family"] for b in output if b["changes"]}),
                unexpanded={k: len(v["frontier"]) for k, v in models.items() if v["frontier"]},
                formal_coverage_verified=False, decision=None)


def review(result, packets=None):
    from branch_receipts import attach

    report = replay(result)
    native = result["claimant_terminal_delivery"]["xiantian_dynamic_conduction"]
    material = native["downstream_route_delivery_index"]["material_review"]
    attach(report, material["source_operands"], packets)
    return report
