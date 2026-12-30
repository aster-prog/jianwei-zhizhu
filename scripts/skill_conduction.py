"""Reconcile specialty computations against the outputs actually delivered.

Specialists read verified return values, or explicit columns captured before
enrichment. Shared action IDs enable a review dependency, never a claim that a
specialist produced a branch. No prompt invocation or remote execution implied.
"""
from collections import Counter, defaultdict
from pathlib import Path

import downstream_provider_trace as trace
from actor_perspective import PREFIX as CONTEXT_PREFIX, perspective_scope
from xiantian_dependency_weights import compare_measurements, measurement

CONTRACT_ID = "JWZ_SKILL_CONDUCTION_V1"
ROOT = Path(__file__).resolve().parent.parent
_digest = trace._digest
EVIDENCE = "case-evidence-model"
CONTEXT = "context-fidelity-engine"
PRECISION = "precision-case-elements"
COURT = "court-foundation-audit"
GOVERNANCE = "parallel-governance-linker"
REGION = "interregional-litigation"
LAW = "legal-knowledge-evidence"
INTENT = "criminal-evidence-inference"
CRIME = "criminal-issue-engine"
JUDGMENT = "criminal-judgment-audit"
ARBITER = "criminal-multiagent-arbiter"
CONTROL = trace.CONTROLLER

# Options are consumed only inside the matching action and specialist. Never
# move an unbound task onto another action in the same case or document.
CATEGORIES = {
    EVIDENCE: ("INTAKE", "RECORD"), CONTEXT: ("INTAKE", "RECORD"),
    PRECISION: ("TIME",), COURT: ("PROCEDURE",), GOVERNANCE: ("PROCEDURE", "TIME"),
    REGION: ("REGION",), LAW: ("LAW",), INTENT: ("TIME", "CHALLENGE"),
    CRIME: ("CRIMINAL",), JUDGMENT: ("PROCEDURE", "CHALLENGE"),
    ARBITER: ("CHALLENGE",), CONTROL: ("HANDOFF",),
}
FORENSIC = {
    CONTEXT: ("CHECK_UNCLOSED_QUOTATION", "COMPARE_SUPPLIED_TEXT_LAYERS",
              "RECONCILE_OCR_WITH_VISIBLE_ORIGINAL", "CHECK_WORD_PARTS_AND_REVISIONS",
              "REVIEW_VERSION_DIFFERENCES", "REVIEW_ANCHOR_MOVEMENT"),
    LAW: ("RECHECK_CITATION_LOCATION", "CHECK_CITATION_VERSION"),
    PRECISION: ("RECONCILE_REPORTED_DATES", "RECHECK_SOURCE_ANCHOR"),
    EVIDENCE: ("RESOLVE_SOURCE_COVERAGE", "VERIFY_ORIGINAL_BYTES", "REPAIR_CONTAINER_LINEAGE",
               "CHECK_SHARED_ORIGIN", "DISAMBIGUATE_VERSION_AND_CONTAINER",
               "RESOLVE_DOCUMENT_REFERENCE", "RECONCILE_OPPOSING_RECORDS", "LOCATE_ACTION_SOURCE"),
}
SOURCE_OPTIONS = {"INTAKE." + task for tasks in FORENSIC.values() for task in tasks}
DEPENDENCIES = ("source_forensic_units.py", "professional_skill_graph.py", "skill_conduction.py",
                "downstream_branch_basis.py", "downstream_provider_trace.py", "xiantian_dependency_weights.py",
                "xiantian_evidence_feedback.py", "xiantian_proposition_review.py",
                "actor_perspective.py", "dossier_perspective.py", "concordia_document.py", "concordia_questions.py",
                "achix/matrix.py", "achix/evidence.py", "achix/hypotheses.py", "achix/diagnosticity.py")
CONTEXT_READERS = (CONTEXT, INTENT, ARBITER, CONTROL)


def _inputs(result, terminal, receipt, index):
    """Use only the registered producer at its exact output or column path."""
    values, refs = {}, defaultdict(list)
    calls = defaultdict(list)
    for call in receipt["calls"]:
        calls[call["provider_id"]].append(call)
    final = {}

    def read(label, function, field=None, mutation=None):
        key = tuple(function.split(":"))
        pid = "scripts/" + function
        origin = "result"
        if mutation:
            path = mutation
        elif key in trace.SKILL_COLUMNS:
            path = trace.SKILL_COLUMNS[key][0]
        elif key in trace.NESTED_RETURNS:
            path = trace.NESTED_RETURNS[key]
        elif field:
            path = trace._ORIGINAL + field
        else:
            origin, path = trace.ALIASES[key]
        raw = trace._get(result if origin == "result" else terminal, path)
        if raw is trace._MISSING or raw is None:
            return
        for c in calls[pid]:
            if key in trace.SKILL_COLUMNS:
                projected = trace.column_projection(key, raw)
                if c.get("skill_return_columns") != projected:
                    continue
                method = "RETURN_COLUMNS"
                digest = projected["sha256"]
            else:
                outputs = [out for out in c["outputs"]
                           if out["origin"] == origin and out["path"] == list(path)
                           and out.get("changed_from_entry", not mutation)]
                if not outputs:
                    continue
                location = (origin, path)
                if location not in final:
                    if index is None:
                        final[location] = _digest(raw)
                    else:
                        final[location] = next((x["final_output_sha256"] for x in index.get(location, ())
                                                if x["binding_status"] == "EXACT_FINAL_OUTPUT_PREFIX_RECEIPT"), None)
                digest = final[location]
                if not digest or not any(x["sha256"] == digest for x in outputs):
                    continue
                method = "MUTATED_FIELD" if mutation else "EXACT_RETURN_FIELD"
            refs[label].append({"call_id": c["call_id"], "origin": origin, "path": list(path),
                                "binding": method, "sha256": digest})
            values[label] = raw

    read("master", "choice_chain_core.py:_master_origin_ledger")
    read("actors", "choice_chain_core.py:_participant_root")
    read("times", "fact_temporal_context.py:build")
    for field in ("locked_goal", "event_evidence_index", "case_original_documents", "reverse_decision_traces"):
        read(field, "context_engine.py:analyze_research_packet", ("research", field))
    read("retrieval", "context_engine.py:_retrieval_evidence_ledger")
    read("foundation", "procedural_foundation_audit.py:audit")
    read("court", "court_foundation_engine.py:audit_court_foundation")
    read("intent", "choice_chain_core.py:_objective_knowledge_conduction")
    read("signed", "authority_universe.py:_signed_norm_derivation")
    read("laws", "authority_universe.py:attach")
    read("charges", "choice_chain_core.py:_criminal_charge_sentence_calibration")
    read("pdf", "choice_chain_core.py:_pdf_ordered_derivation")
    read("strategy", "choice_chain_core.py:_strategy")
    read("feedback", "choice_chain_core.py:_responsibility_traction_network")
    read("nexus", "responsibility_contract.py:_foreign")
    read("regional_review", "foreign_litigation.py:analyze")
    read("core", "governance_linker.py:build_parallel_review")
    read("duty", "role_duty_engine.py:audit")
    read("sanctions", "role_sanction_feedback.py:attach")
    read("elements", "governance_linker.py:extract_precise_elements")
    read("handoff", "governance_linker.py:_case_with_extracted_elements", ("core", "precision_elements"))
    read("sequence", "choice_chain_core.py:_sequence")
    read("proof", "procedure_evidence_engine.py:audit")
    read("delivery", "user_decision_delivery.py:build")
    read("dynamic", "xiantian_conductor.py:build")
    read("official", "authority_universe.py:_official_article_conduction",
         mutation=("legal_authority_universe", "official_article_resolution"))
    return values, refs


def _group(rows, field="action_id"):
    by_id = defaultdict(list)
    for row in rows:
        by_id[row.get(field)].append(row)
    return by_id


def _options(window, epoch, aid):
    if not window:
        return None
    if (window["source_epoch_sha256"] != epoch or window["scope_id"] != aid
            or window["unit"] != "CONDITIONAL_TASK_WINDOW_COUNT"):
        raise AssertionError("SKILL_ACTION_WINDOW_EPOCH_OR_UNIT_DRIFT")
    options = window["option_ids"]
    if (len(set(options)) != len(options) or (window["value"] is not None and
            (type(window["value"]) is not int or window["value"] != len(options)))):
        raise AssertionError("SKILL_ACTION_WINDOW_COUNT_DRIFT")
    return options if window["value"] is not None else None


def _accepts(name, option):
    if option.startswith(CONTEXT_PREFIX):
        return name in CONTEXT_READERS
    return option not in SOURCE_OPTIONS and option.partition(".")[0] in CATEGORIES[name]


def _origin_feedback(professional, checks, window):
    """Project changes to the same verified consumers as the live task set.

    Each comparison uses the specialist's own baseline. Its delta cannot be
    added to another specialist's, even when their task IDs overlap.
    """
    out = {}
    aid, epoch, subject = (window[k] for k in ("scope_id", "source_epoch_sha256", "subject_key"))
    for group, change in professional.get("operators", {}).get("red_team", {}).items():
        if (change["scope_id"] != aid or change["source_epoch_sha256"] != epoch
                or change["subject_key"] != subject or change["unit"] != window["unit"]):
            raise AssertionError("SKILL_REMOVAL_SCOPE_DRIFT")
        gained, lost = set(change["gained_option_ids"]), set(change["lost_option_ids"])
        if (not lost.issubset(professional["task_window"]["option_ids"])
                or gained.intersection(professional["task_window"]["option_ids"])
                or type(change["signed_delta"]) is not int or change["signed_delta"] != len(gained)-len(lost)):
            raise AssertionError("SKILL_REMOVAL_OPTION_DRIFT")
        consumers = {}
        matched = set()
        for name, row in checks.items():
            before = set(row["option_ids"])
            after = (before - lost) | {key for key in gained if _accepts(name, key)}
            if after == before:
                continue
            def measure(tasks):
                return measurement(aid, epoch, subject, "specialist_review_tasks." + name,
                                   window["unit"], len(tasks), status="EXACT_CONDITIONAL", option_ids=tasks)
            delta = compare_measurements(measure(before), measure(after))
            consumers[name] = {k: delta[k] for k in ("before_value", "after_value", "signed_delta",
                                                       "zero_meaning", "gained_option_ids", "lost_option_ids")}
            matched.update(before ^ after)
        out[group] = {**change, "by_specialist": consumers,
                      "unbound_option_ids": sorted((gained | lost) - matched)}
    return out


def _record_feedback(report):
    """Retain shared document and rule changes without personal context tasks."""
    out = {}
    for group, effect in report.items():
        changes = {key: [op for op in effect[key] if not op.startswith(CONTEXT_PREFIX)]
                   for key in ("gained_option_ids", "lost_option_ids")}
        if any(changes.values()):
            out[group] = changes
    return out


def build(result, terminal, provider_trace, branch_basis=None, trace_index=None):
    epoch = terminal["machine_context_intake"]["corpus_sha256"]
    trace.validate_receipt(provider_trace, epoch)
    basis = branch_basis if branch_basis is not None else terminal.get("downstream_branch_basis", {})
    if any(item.get("source_epoch_sha256", epoch) != epoch for item in (
            basis, basis.get("source_forensic_units", {}), basis.get("professional_skill_graph", {}))):
        raise AssertionError("SKILL_BASIS_SOURCE_EPOCH_DRIFT")
    v, refs = _inputs(result, terminal, provider_trace, trace_index)
    identities = {**provider_trace["expert_capability_mapping"], **provider_trace["controller_capability_mapping"]}
    if set(identities) != set(CATEGORIES):
        raise AssertionError("SKILL_REGISTRY_DRIFT")
    calls = {c["call_id"]: c for c in provider_trace["calls"]}
    actions = {a["action_id"]: a for a in v.get("master", [])}
    dynamic = v.get("dynamic", {})
    records = dynamic.get("dependency_weight_contract", {}).get("proposition_review", {})
    reviews = records.get("by_action", {})
    perspectives = records.get("actor_perspectives", {}).get("by_action", {})
    withdrawals = records.get("origin_removal_effects", {})
    professional = basis.get("professional_skill_graph", {}).get("by_action", {})
    forensic = basis.get("source_forensic_units", {}).get("by_action", {})
    branch_rows = basis.get("branch_basis", [])
    delivery = v.get("delivery", {}).get("branches", [])
    by_branch = {b["branch_id"]: b for b in delivery}
    if branch_rows and delivery and [b["branch_id"] for b in branch_rows] != list(by_branch):
        raise AssertionError("SKILL_ORIGINAL_BRANCH_ORDER_DRIFT")
    branches = {}
    grounded = set()
    for row in branch_rows:
        b = by_branch.get(row["branch_id"])
        if not b:
            continue
        aids = row["original_action_basis_ids"]
        if (row["source_reference"] != b["source_reference"] or
                aids != [a["action_id"] for a in b.get("original_actions", [])]):
            raise AssertionError("SKILL_BRANCH_ORIGINAL_ACTION_DRIFT")
        grounded.update(aids)
        branches[row["branch_id"]] = {"action_ids": list(aids), "direct_checks": []}
    doc_roots = {doc["doc_id"]: doc["source_root"] for doc in terminal["machine_context_intake"]["sources"]}
    local = {aid: {} for aid in actions}
    subjects = {}
    for aid, action in actions.items():
        review = reviews.get(aid, {})
        if review and (review["action_id"] != aid or review.get("source_digest") != action["source_record_digest"]):
            raise AssertionError("SKILL_RECORD_REVIEW_ORIGINAL_DRIFT")
        if aid not in grounded:
            continue
        window = professional.get(aid, {}).get("task_window")
        if window and window["subject_key"] != _digest([action["case_id"], action["actor_ids"]]):
            raise AssertionError("SKILL_TASK_SUBJECT_DRIFT")
        perspective = perspectives.get(aid)
        if window and "dynamic" in v and (perspective != professional[aid].get("actor_perspective")
                or (perspective and (perspective["action_id"] != aid or perspective["case_id"] != action["case_id"]
                    or perspective["source_record_digest"] != action["source_record_digest"]))):
            raise AssertionError("SKILL_PERSPECTIVE_ORIGINAL_DRIFT")
        subjects[aid] = (_options(window, epoch, aid), forensic.get(aid, {}).get("review_tasks"),
                         _options(review.get("review_windows"), epoch, aid))

    def attach(name, aid, facts):
        if aid not in actions:
            return
        prof, source, original = subjects.get(aid, (None, None, None))
        perspective = perspectives.get(aid)
        options = [op for op in prof or () if _accepts(name, op)
                   and (perspective or not op.startswith(CONTEXT_PREFIX))]
        if perspective and aid in grounded and name in CONTEXT_READERS:
            facts["perspective_status"] = perspective["status"]
            facts["diagnostic_action_ids"] = perspective["diagnostic_action_ids"]
            facts["contradictions"] = perspective["contradictions"]
            facts["actor_intent_established"] = None
        matched = [op for op in source or () if op in FORENSIC.get(name, ())]
        options.extend("INTAKE." + op for op in matched)
        if matched:
            facts["source_task_refs"] = matched
        if name == EVIDENCE:
            facts["proposition_task_refs"] = sorted(original or ())
        local[aid][name] = {"checks": facts, "option_ids": sorted(set(options))}

    skills = {}
    def register(name, needs, computations, *, state=None):
        definition = (ROOT / "skills" / name / "SKILL.md").read_bytes()
        if "name: " + name not in definition.decode().splitlines():
            raise AssertionError("SKILL_DEFINITION_NAME_DRIFT")
        bindings = {k: refs[k] for k in needs if refs.get(k)}
        consumed = sorted({r["call_id"] for group in bindings.values() for r in group}, key=lambda x: calls[x]["entry_order"])
        registered = identities[name]["actual_function_call_ids"]
        if not set(consumed) <= set(registered):
            raise AssertionError("SKILL_UNREGISTERED_PROVIDER")
        missing = [k for k in needs if k not in bindings]
        skills[name] = {"definition_sha256": trace._sha(definition),
                        "input_bindings": bindings, "consumed_call_ids": consumed,
                        "uncredited_call_ids": [c for c in registered if c not in consumed],
                        "missing_or_changed_inputs": missing,
                        "status": ("NO_RETURN_BOUND" if not consumed else "PARTIAL_INPUTS" if missing
                                   else state or "REVIEW_CALCULATED"),
                        "output": computations}

    # Participant, source, date and role are independently joined. File IDs on
    # their own do not establish independence, source authenticity, or intent.
    actors = _group(v.get("actors", {}).get("actions", []))
    times = _group(v.get("times", {}).get("fact_context_rows", []))
    evidence = v.get("event_evidence_index", {}).get("event_assessments", {})
    seq = _group(v.get("sequence", []), "source_human_action_id")
    proof = _group(v.get("proof", []))
    roots = defaultdict(set)
    for aid, a in actions.items():
        roots[a.get("source_root")].add(aid)
        participants = [x for x in actors[aid] if x.get("source_record_digest") == a["source_record_digest"]]
        rev = reviews.get(aid, {})
        attach(EVIDENCE, aid, {"participant_source_bound": bool(participants), "temporal_rows": len(times[aid]),
                "review_state": rev.get("state"), "shared_origin_conflicts": len(rev.get("same_origin_conflicts", [])),
                "unresolved_documents": len([x for x in a.get("evidence_refs", []) if x not in doc_roots])})
        e = evidence.get(aid)
        if e and e.get("event_id") == aid:
            attach(CONTEXT, aid, {"missing_documents": len(e["missing_loaded_documents"]),
                                  "source_groups": len(e["independent_source_root_groups"]),
                                  "record_refs_same": e["source_refs"] == a["evidence_refs"]})
        nodes = [x for x in seq[aid] if x.get("source_record_digest") == a["source_record_digest"]
                 and x.get("case_id") == a["case_id"] and x.get("source_root") == a["source_root"]]
        routes = [x for x in proof[aid] if x.get("case_id") == a["case_id"] and x.get("source_root") == a["source_root"]]
        if nodes or routes:
            attach(PRECISION, aid, {"actor_bound": any(n["canonical_actor_id"] in a["actor_ids"] for n in nodes),
                    "date_bound": bool(a["occurred_at"] and any(n["occurred_at"] == a["occurred_at"] for n in nodes)),
                    "burden_subject_pending": sum(bool(r["case_specific_burden_subject_pending"]) for r in routes),
                    "procedure_route_count": len(routes)})
    register(EVIDENCE, ("master", "actors", "times"), {"original_actions": len(actions),
             "reused_source_roots": sum(bool(k) and len(a) > 1 for k, a in roots.items())})
    docs = v.get("case_original_documents", [])
    register(CONTEXT, ("locked_goal", "event_evidence_index", "case_original_documents", "retrieval"),
             {"original_goal_matches": v["locked_goal"] == result.get("protected_goal") if "locked_goal" in v else None,
              "source_root_mismatches": sum(doc_roots.get(x["doc_id"]) != x["source_root"] for x in docs),
              "retrieval_anomalies": len(v["retrieval"]["anomalies"]) if "retrieval" in v else None})
    graph = v.get("elements", {})
    register(PRECISION, ("elements", "handoff", "sequence", "proof"),
             {"extraction_handoff_matches": graph == v["handoff"] if graph and "handoff" in v else None,
              "ambiguous_items": len(graph.get("ambiguous_or_exceptional", [])) if graph else None,
              "undated_extractions": len(graph.get("unknown_date_events", [])) if graph else None})

    audit = v.get("foundation", {})
    foundation = audit.get("institutional_procedural_foundation", {})
    nodes = foundation.get("nodes", [])
    missing_nodes = [i for i, n in enumerate(nodes) if not n.get("original_record_ids")]
    court_cases = {n.get("case_id") for n in nodes}
    missing_by_case = Counter(nodes[i].get("case_id") for i in missing_nodes)
    register(COURT, ("foundation", "court"),
             {"activated": v.get("court", {}).get("activated"),
              "missing_record_node_indices": missing_nodes,
              "claimant_actions_for_missing_records": [i for i in missing_nodes if nodes[i].get("claimant_action")],
              "missing_original_count": len(audit["missing_originals"]) if audit else None})
    nexus = v.get("nexus", {}).get("activated")
    adapter = v.get("regional_review", {}) if nexus else {}
    questions = adapter.get("review_questions", [])
    register(REGION, ("nexus", "regional_review") if nexus else ("nexus",),
             {"activated": nexus, "route": adapter.get("route"),
              "required_records_by_issue": {q["key"]: sorted(set(q.get("missing", []))) for q in questions},
              "authority_and_material_present": [q["key"] for q in questions if q.get("authority_refs") and q.get("fact_refs")],
              "substantive_rules_state": adapter.get("substantive_law_rules_state")},
             state="NO_REGIONAL_TRIGGER" if nexus is False else None)

    # Supplying a judgment creates a reverse-reading task. Missing judicial
    # sections or missing procedural originals remain separate from merits.
    traces = v.get("reverse_decision_traces", [])
    judgments = {}
    for item in traces:
        present = {s["section"] for s in item["trace"] if s.get("spans")}
        judgments[item["doc_id"]] = [s for s in ("result", "reasoning", "facts", "issues") if s not in present]
    register(JUDGMENT, ("foundation", "pdf", "reverse_decision_traces"),
             {"missing_sections_by_document": judgments,
              "first_pending_source_stage": v.get("pdf", {}).get("first_incomplete_stage"),
              "procedure_originals_pending": bool(missing_nodes or audit.get("missing_originals")) if audit else None,
              "criminal_judgment_identity_verified": None},
             state="JUDGMENT_INPUT_PENDING" if not judgments else "JUDGMENT_STRUCTURE_REVIEW")

    # Roles need the actual event and actor, not just an organization name.
    chronology = _group(v.get("core", {}).get("chronological_rows", []), "event_id")
    sanctions = _group(v.get("sanctions", []))
    duties = defaultdict(list)
    for duty in v.get("duty", []):
        for aid in duty.get("actual_event_ids") or ():
            duties[aid].append(duty)
    signed = _group(v.get("signed", {}).get("branch_rows", []))
    intent = _group(v.get("intent", {}).get("records", []))
    laws = v.get("laws", {})
    matrix = _group(laws.get("per_event_element_proof_matrix", []), "source_action_id")
    hypotheses = _group(laws.get("per_event_offense_hypotheses", []), "source_action_id")
    for aid, a in actions.items():
        paths = a["responsibility_exact_path_ids_by_domain"]
        matching = [s for s in sanctions[aid] if s["case_id"] == a["case_id"] and
                    s["source_root"] == a["source_root"] and s["exact_liability_paths_by_domain"] == paths]
        if matching or duties[aid] or chronology[aid]:
            same_person = [d for d in duties[aid] if d["actor_id"] in a["actor_ids"]]
            attach(GOVERNANCE, aid, {"same_person_duties": len(same_person),
                    "duties_pending": sum(not d["duty_is_established"] for d in same_person),
                    "same_person_chronology": any(r["actor"] in a["actor_ids"] for r in chronology[aid]),
                    "sanction_feedback_exact": bool(matching),
                    "operator_unresolved": any(s["actual_operator_unknown_and_sanctions_not_attributed"] for s in matching)})
        rows = [r for r in signed[aid] if r["source_record_digest"] == a["source_record_digest"]]
        records = [i for i in intent[aid] if i["actor_id"] in a["actor_ids"] and i["source_root"] == a["source_root"]]
        if rows or records:
            attach(INTENT, aid, {"signed_branch_types": sorted({x["signed_branch"] for x in rows}),
                    "same_actor_inquiries": len(records),
                    "with_prior_notice_leads": sum(bool(i["prior_notice_action_ids"]) for i in records),
                    "unopposed_inquiries": sum(not i["opposing_explanations_test_after_positive_proposition"] for i in records),
                    "intent_established": None})
        queries = [m for m in matrix[aid] if m["original_source_root"] == a["source_root"]
                   and m["source_case_id"] == a["case_id"] and m["original_actor_ids"] == a["actor_ids"]]
        if queries:
            attach(LAW, aid, {"element_version_states": dict(sorted(Counter(
                str(m["statutory_version_state"]) for m in queries).items())),
                "missing_passage_count": sum(not m["verbatim_original_passages"] for m in queries)})
        crimes = [h for h in hypotheses[aid] if h["original_actor_ids"] == a["actor_ids"]]
        if crimes:
            items = [e for h in crimes for e in h["elements_and_case_evidence"]]
            attach(CRIME, aid, {"hypotheses": len(crimes), "elements": len(items),
                    "without_record_passage": sum(not e["recorded_evidence_passages"] for e in items),
                    "elements_with_unproved_facts": sum(bool(e["unproved_element_facts"]) for e in items),
                    "no_alternative_explanation": sum(not e["contrary_evidence_and_alternative_explanations"] for e in items),
                    "guilt": None})
        if a["case_id"] in court_cases and proof[aid]:
            attach(COURT, aid, {"procedure_route_count": len(proof[aid]),
                    "case_originals_to_check": missing_by_case[a["case_id"]]})
        linked = sorted(set(a.get("evidence_refs", [])) & judgments.keys())
        if linked:
            attach(JUDGMENT, aid, {"cited_judgments": linked, "sections_to_retrieve": sum(len(judgments[j]) for j in linked)})
        if nexus and adapter and any(op.startswith("REGION.") for op in (subjects.get(aid, (None,))[0] or ())):
            attach(REGION, aid, {"regional_tasks": sum(bool(q.get("missing")) for q in questions),
                                 "nexus_at_action_verified": None})

    register(GOVERNANCE, ("core", "duty", "sanctions"), {"unassigned_duties":
             sum(not x.get("actual_event_ids") for x in v.get("duty", [])) if "duty" in v else None})
    register(INTENT, ("intent", "signed"), {"actions_without_joint_review":
             sum(not (intent[aid] and signed[aid]) for aid in actions)})
    requests = v.get("official", {}).get("requests", [])
    register(LAW, ("laws", "official", "retrieval"), {
             "official_texts_pending": sum(not x.get("article_text") for x in requests) if "official" in v else None,
             "retrieval_original_matches": v.get("retrieval", {}).get("locally_verified_count"),
             "historical_applicability_verified": None})
    register(CRIME, ("laws", "charges"), {"charge_candidates":
             len(v["charges"]["charge_candidates"]) if "charges" in v else None,
             "actions_with_hypotheses": sum(CRIME in x for x in local.values())})

    # Account for every action-specific route in both directions. A procedural
    # inquiry or a weak criminal lead cannot erase a civil or governance path.
    feedback = _group(v.get("feedback", {}).get("responsibility_to_evidence_and_duty_feedback", []))
    for aid, a in actions.items():
        if feedback[aid]:
            expected = {(d, p) for d, paths in a["responsibility_exact_path_ids_by_domain"].items() for p in paths}
            observed = {(r["domain"], r["path_id"]) for r in feedback[aid]}
            checks = local[aid]
            questions = set()
            if expected != observed:
                questions.add("RECONCILE_EXACT_ROUTES")
            if checks[EVIDENCE]["checks"]["review_state"] in (None, "UNKNOWN", "CONFLICT"):
                questions.add("REVIEW_EVIDENCE_GAP_OR_CONFLICT")
            if CRIME in checks and checks[CRIME]["checks"]["elements_with_unproved_facts"]:
                questions.add("VERIFY_UNPROVED_ELEMENTS")
            if CRIME in checks and (INTENT not in checks or not checks[INTENT]["checks"]["same_actor_inquiries"]):
                questions.add("LOCATE_SAME_ACTOR_INQUIRY")
            if GOVERNANCE in checks and not checks[GOVERNANCE]["checks"]["same_person_duties"]:
                questions.add("VERIFY_ACTOR_DUTY")
            attach(ARBITER, aid, {"pending_comparisons": sorted(questions),
                    "preserved_domains": sorted({d for d, _ in expected & observed}),
                    "missing_exact_paths": len(expected - observed), "extra_exact_paths": len(observed - expected)})
        if aid in grounded and "delivery" in v:
            attach(CONTROL, aid, {"in_dynamic_review": aid in reviews or aid in perspectives,
                                  "in_perspective_review": aid in perspectives})
    strategy = v.get("strategy", {})
    register(ARBITER, ("strategy", "feedback"), {
             "claimant_actions": len(strategy["claimant_first_attacks"]) if strategy else None,
             "pending_actions": sum(bool(x[ARBITER]["checks"]["pending_comparisons"])
                                    for x in local.values() if ARBITER in x)})

    # The same task can be referenced by several specialties. Count it once
    # per action. Do not add counts across subjects, or treat gaps as zero.
    by_action = {}
    for aid, checks in local.items():
        prof, source, original = subjects.get(aid, (None, None, None))
        seen = {t for row in checks.values() for t in row["option_ids"]}
        pending = sorted(set(prof or ()) - seen)
        source_pending = sorted(task for task in source or () if "INTAKE." + task not in seen)
        complete = prof is not None and source is not None and not pending and not source_pending
        task_window = measurement(aid, epoch, _digest([actions[aid]["case_id"], actions[aid]["actor_ids"]]),
                "specialist_review_tasks", "CONDITIONAL_TASK_WINDOW_COUNT", len(seen) if complete else None,
                status="EXACT_CONDITIONAL" if complete else "UNKNOWN", option_ids=seen,
                sources=forensic.get(aid, {}).get("bound_doc_ids", []))
        changes = _origin_feedback(professional[aid], checks, task_window) if prof is not None and dynamic else {}
        for group, change in changes.items():
            revision = withdrawals.get(group, {}).get("changed_perspectives", {}).get(aid)
            if revision:
                # Different records can contradict the same explanation. The
                # task count alone cannot show which contradiction survived.
                change["perspective_after"] = {k: revision[k] for k in
                    ("status", "diagnostic_action_ids", "contradictions", "visible_record_ids")}
        by_action[aid] = {"specialists": checks, "task_window": task_window,
                          "origin_removal_feedback": changes,
                          "review_sha256": _digest([aid, checks, task_window, changes]),
                          "unbound_forensic_tasks": source_pending,
                          "unbound_professional_options": pending, "grounded_in_branch": aid in grounded,
                          "professional_window_present": prof is not None, "source_window_present": source is not None,
                          "proposition_window_present": original is not None}
    scopes = {r["branch_id"]: r for r in dynamic.get("branch_inventory", [])}
    record_only = {}
    for aid in perspectives.keys() & by_action.keys():
        current = by_action[aid]
        ordinary = _record_feedback(current["origin_removal_feedback"])
        tasks = [op for op in current["task_window"]["option_ids"] if not op.startswith(CONTEXT_PREFIX)]
        record_only[aid] = (_digest([aid, epoch, actions[aid]["source_record_digest"],
                                    reviews.get(aid), tasks, ordinary]), sorted(ordinary))
    route_index = dynamic.get("downstream_route_delivery_index", {})
    projections = {r["branch_id"]: r["projected_condition"] for r in route_index.get("rows", [])
                   if r.get("projected_condition")}
    operands = route_index.get("material_review", {}).get("source_operands", {})
    for b in branch_rows:
        bid = b["branch_id"]
        if bid not in branches:
            continue
        row = branches[bid]
        aids = row["action_ids"]
        # Direct checks can be document-only. Never attach a new action.
        law = b.get("legal_basis", {})
        if "official" in v and law.get("exact_official_article_request_refs"):
            row["direct_checks"].append(LAW)
        documents = b.get("evidence_basis", {}).get("branch_related_document_ids", [])
        if any(d in judgments for d in documents):
            row["direct_checks"].append(JUDGMENT)
        # Keep the original source binding even when a branch explicitly
        # concerns another party. A source reference conveys no private view.
        personal = [aid for aid in aids if perspective_scope(scopes.get(bid), actions.get(aid),
                                                             perspectives.get(aid))]
        row["perspective_action_ids"] = personal
        scope = [record_only[aid][0] if aid in record_only and aid not in personal
                 else by_action[aid]["review_sha256"] for aid in aids if aid in by_action]
        row["review_sha256"] = _digest([bid, scope]) if scope else None
        # A material projection may consult source-dependent checks without
        # changing the branch's action attribution, review digest or weight.
        projection = projections.get(bid)
        if not aids and projection and actions:
            if (projection != b["dynamic_route_linkage"].get("projected_condition")
                    or projection["source_record_sha256"] != b["source_reference"]["source_record_sha256"]
                    or projection["scope"] != "MATERIAL_REVIEW_ONLY"):
                raise AssertionError("SKILL_MATERIAL_BRANCH_DRIFT")
            material = []
            for link in projection["links"]:
                aid = link["action_id"]
                operand = operands[aid]
                if aid not in actions or any(actions[aid][k] != operand[k] for k in (
                        "case_id", "actor_ids", "source_root", "occurred_at", "source_record_digest")):
                    raise AssertionError("SKILL_MATERIAL_ACTION_DRIFT")
                allowed = perspective_scope(scopes.get(bid), actions[aid], perspectives.get(aid))
                groups = sorted(by_action[aid]["origin_removal_feedback"])
                if aid in record_only and not allowed:
                    groups = record_only[aid][1]
                material.append({**link, "scope": projection["scope"], "origin_removal_groups": groups,
                                 "perspective_origin_removal_groups": [g for g in groups if allowed
                                      and aid in withdrawals[g].get("changed_perspectives", {})]})
            row["material_review_refs"] = material
    register(CONTROL, ("delivery", "dynamic"), {"branch_count": len(delivery) if "delivery" in v else None,
             "branches_with_action_checks": sum(bool(set(x["action_ids"]) & by_action.keys()) for x in branches.values()),
             "branches_without_original_action": sum(not x["action_ids"] for x in branches.values()),
             "branches_with_material_refs_only": sum(bool(x.get("material_review_refs")) for x in branches.values()),
             "actions_with_origin_feedback": sum(bool(x["origin_removal_feedback"]) for x in by_action.values()),
             "actions_with_unbound_options": sum(bool(a["unbound_professional_options"]) for a in by_action.values())})
    for name, skill in skills.items():
        skill["action_check_count"] = sum(name in item for item in local.values())
    source_files = {name: trace._sha((ROOT / "scripts" / name).read_bytes()) for name in DEPENDENCIES}
    summary = {"contract_id": CONTRACT_ID, "source_epoch_sha256": epoch,
               "provider_receipt_sha256": provider_trace["receipt_sha256"],
               "calculation_source_sha256": source_files["skill_conduction.py"],
               "dependency_source_sha256": source_files,
               "skills": skills, "by_action": by_action, "by_branch": branches,
               "status_counts": dict(sorted(Counter(s["status"] for s in skills.values()).items())),
               "scope": "LOCAL_REVIEW_TASKS_ONLY", "independent_model_calls_claimed": False,
               "legal_strength": None, "decision_owner": "USER"}
    summary["receipt_sha256"] = _digest(summary)
    return summary
