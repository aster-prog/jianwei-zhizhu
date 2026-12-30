"""Cross-device source consistency and atomic-release preflight.

Device B must test exactly the remote release observed by Device A. The
Plugin Creator expected_release_id is the optimistic write lease. This module
creates/checks byte-level snapshots; it does not claim to publish remotely.
"""
from __future__ import annotations
import argparse
import ast
import hashlib
import json
import re
from pathlib import Path
import tarfile
import zipfile

REQUIRED = (
    'scripts/choice_chain_core.py', 'scripts/continuity_conductor.py',
    'scripts/branch_replay.py', 'scripts/branch_receipts.py', 'scripts/checkpoint_review.py',
    'scripts/auxiliary_services.py', 'mcp.json', '.mcp.json',
    'scripts/responsibility_contract.py', 'scripts/litigation_core.py',
    'scripts/live_engine.py', 'skills/case-issue-engine/SKILL.md',
    'plugin.json', '.codex-plugin/plugin.json',
    'contracts/claimant-substantive-delivery.schema.json',
    'scripts/xiantian_conductor.py', 'scripts/dossier_responsibility_review.py', 'scripts/docket_intake.py',
    'skills/case-issue-engine/xiantian.md',
    'scripts/xiantian_dependency_weights.py', 'scripts/xiantian_branch_operands.py',
    'scripts/docx_views.py', 'third_party/docx-trackdiff-LICENSE.txt',
    'scripts/clause_index_audit.py', 'third_party/Elysia4-LICENSE.txt',
    'scripts/source_forensic_units.py', 'scripts/professional_skill_graph.py',
    'scripts/skill_conduction.py', 'scripts/downstream_branch_basis.py', 'scripts/downstream_provider_trace.py',
    'skills/case-evidence-model/SKILL.md',
    'skills/context-fidelity-engine/SKILL.md',
    'skills/court-foundation-audit/SKILL.md',
    'skills/criminal-evidence-inference/SKILL.md',
    'skills/criminal-issue-engine/SKILL.md',
    'skills/criminal-judgment-audit/SKILL.md',
    'skills/criminal-multiagent-arbiter/SKILL.md',
    'skills/interregional-litigation/SKILL.md',
    'skills/legal-knowledge-evidence/SKILL.md',
    'skills/parallel-governance-linker/SKILL.md',
    'skills/precision-case-elements/SKILL.md',

    'scripts/actor_perspective.py', 'scripts/dossier_perspective.py', 'scripts/concordia_document.py', 'scripts/concordia_questions.py',
    'scripts/achix/__init__.py', 'scripts/achix/matrix.py', 'scripts/achix/evidence.py',
    'scripts/achix/hypotheses.py', 'scripts/achix/diagnosticity.py',
    'third_party/concordia-LICENSE.txt', 'third_party/achix-LICENSE.txt', 'third_party/perspective_sources.json',
    'scripts/xiantian_proposition_review.py', 'scripts/source_citation_review.py',
    'scripts/xiantian_lifecycle.py', 'scripts/xiantian_composition.py',
)
EXCLUDES = {'.DS_Store'}


def snapshot(root: Path) -> dict:
    """Generate a reproducible source inventory; source is never inferred from a version."""
    if not root.is_dir():
        raise FileNotFoundError(root)
    files = {}
    for path in root.rglob('*'):
        if not path.is_file() or '__pycache__' in path.parts or path.suffix == '.pyc':
            continue
        relative = path.relative_to(root).as_posix()
        if path.name in EXCLUDES or relative.startswith('.git/'):
            continue
        raw = path.read_bytes()
        files[relative] = {'sha256': hashlib.sha256(raw).hexdigest(), 'bytes': len(raw)}
    return {'format': 'JWZ-SOURCE-SNAPSHOT-v1', 'file_count': len(files),
            'files': dict(sorted(files.items()))}


def compare(current: dict, expected: dict) -> dict:
    a = current['files']; b = expected['files']
    missing = sorted(set(b) - set(a))
    unexpected = sorted(set(a) - set(b))
    modified = sorted(p for p in set(a) & set(b) if a[p]['sha256'] != b[p]['sha256'])
    return {'equal': not(missing or unexpected or modified), 'missing': missing,
            'unexpected': unexpected, 'modified': modified,
            'current_count': len(a), 'expected_count': len(b)}


def verify(root: Path, remote: dict | None, *, structural_only: bool=False) -> dict:
    """Independent *online* file inventory and digest gate; never self-certify.

    Supports the historical {files:path->size,sha256:path->digest} contract and
    current {files:path->{bytes,sha256}} snapshots.  Missing hashes FAIL.
    """
    local=snapshot(root)['files']
    errors=[]
    try:
        mains=json.loads((root/'plugin.json').read_text(encoding='utf-8'))
        codex=json.loads((root/'.codex-plugin/plugin.json').read_text(encoding='utf-8'))
        if mains['name']!=codex['name'] or mains['version']!=codex['version']:
            errors.append('VERSION_MISMATCH')
        a=mains['extensions']['com.openai']['interface'];b=codex['interface']
        for field in ('displayName','shortDescription','longDescription','developerName','category','capabilities','defaultPrompt'):
            if a.get(field)!=b.get(field):errors.append('MANIFEST_INTERFACE_DRIFT:'+field)
    except (OSError,ValueError,KeyError,TypeError) as e:
        errors.append('MANIFEST_UNREADABLE:'+str(e))
        mains={}
    try:assert_entry_wiring(root)
    except (AssertionError,ValueError,OSError,SyntaxError) as e:errors.append('ENTRY_WIRING:'+str(e))
    for rel in local:
        path=root/rel
        try:
            if path.suffix=='.py':ast.parse(path.read_text(encoding='utf-8'),filename=rel)
            elif path.suffix=='.json':json.loads(path.read_text(encoding='utf-8'))
        except (SyntaxError,ValueError,UnicodeError) as e:errors.append('INVALID_SOURCE:'+rel+':'+str(e))
    if remote is None:
        if not structural_only:errors.append('REMOTE_FILE_INVENTORY_REQUIRED')
        remote_files={}
    elif not isinstance(remote.get('files'),dict):
        errors.append('INVALID_REMOTE_INVENTORY');remote_files={}
    else:
        remote_files=remote['files']
        missing=sorted(set(remote_files)-set(local));extra=sorted(set(local)-set(remote_files))
        if missing:errors.append('MISSING_REMOTE_FILES:'+','.join(missing[:12]))
        if extra:errors.append('UNEXPECTED_LOCAL_FILES:'+','.join(extra[:12]))
        declared={k:(v.get('sha256') if isinstance(v,dict) else (remote.get('sha256') or {}).get(k)) for k,v in remote_files.items()}
        if set(declared)!=set(remote_files) or any(not isinstance(v,str) or len(v)!=64 for v in declared.values()):
            errors.append('REMOTE_SHA256_REQUIRED: full independently observed digests')
        else:
            drift=[k for k in set(local)&set(declared) if local[k]['sha256']!=declared[k]]
            if drift:errors.append('DRIFTED_FILE_SHA256:'+','.join(sorted(drift)[:12]))
        byte_drift=[k for k in set(local)&set(remote_files) if
                    (remote_files[k].get('bytes') if isinstance(remote_files[k],dict) else remote_files[k]) != local[k]['bytes']]
        if byte_drift:errors.append('DRIFTED_FILE_BYTES:'+','.join(sorted(byte_drift)[:12]))
        if remote.get('version')!=mains.get('version'):errors.append('REMOTE_VERSION_MISMATCH')
        if not remote.get('release_id'):errors.append('REMOTE_RELEASE_ID_MISSING')
    return {'passed':not errors,'errors':errors,'source_parity_verified':remote is not None and not errors,
            'local_file_count':len(local),'remote_file_count':len(remote_files),
            'release_id':remote.get('release_id') if isinstance(remote,dict) else None}


def assert_entry_wiring(root: Path) -> dict:
    """Static entry contract; dynamic integration still needs real full-engine tests."""
    missing = [p for p in REQUIRED if not (root / p).is_file()]
    if missing:
        raise AssertionError('remote release missing mandatory files: ' + repr(missing))
    a = json.loads((root / 'plugin.json').read_text(encoding='utf-8'))
    b = json.loads((root / '.codex-plugin/plugin.json').read_text(encoding='utf-8'))
    if a['version'] != b['version'] or a['name'] != b['name']:
        raise AssertionError('V1/V2 release manifest version/name mismatch')
    current = (root / 'scripts/choice_chain_core.py').read_text(encoding='utf-8')
    if ('hypotheses_by_domain' not in current or
        'investigative_hypothesis_id' not in current or
        'hypothesis-first investigation silently dropped' not in current or
        'zero_root_investigation_seed' not in current or
        'adjudication_only_reference' not in current or
        'source_anchored_signal_tags' not in current):
        raise AssertionError('investigation-first existing-path runtime and reverse verification missing')
    authority=(root/'scripts/authority_universe.py').read_text(encoding='utf-8')
    required_reverse=('per_event_element_proof_matrix','statutory_element_offense_proof_matrix',
        'per_event_offense_hypotheses','offense_hypotheses_from_suspicion',
        'all_received_source_reverse_inventory','statutory_element_reverse_inquiry_ids',
        'semantic_reexamination_scope','ELEMENT_UNPROVED_REVERSE_SOURCE_REVIEW')
    if any(token not in authority for token in required_reverse):
        raise AssertionError('zero-root element-driven reverse inquiry not actually wired')
    if any(token not in authority for token in ('_carry_exact_paths', '_event_paths',
        'signed_origin_norm_candidates', 'signed_second_layer_norm_candidates',
        'inherited_source_record_digest')):
        raise AssertionError('0-root to signed layers original-route stage projection absent')
    if any(token not in authority for token in ('_signed_second_layer', 'second_layer_derivation', 'signed_second_layer_review_ids', 'CANDIDATE_POSITIVE_TWO_CRIME_HYPOTHESIS_PENDING')):
        raise AssertionError('signed +1/-1 -> +2/-2 inherited element and liability chain missing')
    registry=json.loads((root/'rules/authority_universe.json').read_text(encoding='utf-8'))
    if any(len(item.get('element_inquiry_axes') or []) != len(item['specific_elements_to_prove'])
           for item in registry['routes']):
        raise AssertionError('statutory element-to-investigation mapping incomplete')
    rules = json.loads((root / 'rules/core_rules.json').read_text(encoding='utf-8'))
    if rules.get('investigative_hypothesis_contract',{}).get('never_predetermine_guilt_or_exoneration') is not True:
        raise AssertionError('investigation-first normative contract absent')
    skill = (root / 'skills/case-issue-engine/SKILL.md').read_text(encoding='utf-8')
    if 'python scripts/live_engine.py --input' not in skill:
        raise AssertionError('public skill still points at outdated entry')
    for entry in (root / 'skills').rglob('SKILL.md'):
        body = entry.read_text(encoding='utf-8')
        declared = re.search(r'唯一(?:公开)?入口|(?:only|sole) (?:public |global )?entry', body, re.I)
        commands = re.findall(r'python(?:3)?\s+scripts/(\S+?\.py)\s+--input', body)
        if (declared and not commands) or any(c != 'live_engine.py' for c in commands):
            raise AssertionError(f'outdated public entry in {entry.relative_to(root)}')
    if '[先天硬门](xiantian.md)' not in skill:
        raise AssertionError('Xiantian primary skill mandatory reference absent')
    live = ast.parse((root / 'scripts/live_engine.py').read_text(encoding='utf-8'))
    methods = {n.name: n for n in live.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
    if any(name not in methods for name in ('run_unified_case', 'bind_shared_responsibility', 'verify_core_zero')):
        raise AssertionError('shared responsibility bridge missing')
    if any(name not in methods for name in ('build_claimant_terminal_delivery', 'validate_claimant_terminal_delivery')):
        raise AssertionError('claimant substantive three-tier terminal not compiled')
    entry_source=(root/'scripts/live_engine.py').read_text(encoding='utf-8')
    required_delivery=('EXPOSED_PROHIBITION_LIABILITY', 'ALL_ACTOR_CRIMINAL_ELEMENTS',
        'CLAIMANT_RELIEF_STRUCTURAL_LEVERAGE', 'TERMINAL_POLICE_COLLECTION_GUIDE_INVALID')
    if any(x not in entry_source for x in required_delivery):
        raise AssertionError('substantive terminal first or police-guide ban missing')
    if not (root/'scripts/official_practice_signals.py').is_file() or not (root/'rules/official_practice_sources.json').is_file():
        raise AssertionError('verified guiding cases and two-highs two-ministries 0-root source channel missing')
    if "_load('official_practice_signals').attach(case,result,claimant_delivery)" not in entry_source:
        raise AssertionError('official practice source detached from zero-root and actual terminal')
    practice=(root/'scripts/official_practice_signals.py').read_text(encoding='utf-8')
    if any(x not in practice for x in ('withdrawn_guiding_case_ids','by_original_action_id','PUBLIC_SIGNAL_RELIEF_ANNOTATION_BROKEN')):
        raise AssertionError('guiding-case withdrawal and claimant route propagation absent')
    # The public entry now scopes the single-run raw extraction observation
    # before executing the existing controller. Follow only the exact, sole
    # unconditional delegated body under that context, never a detached
    # helper elsewhere in the module; the former direct entry remains valid.
    run_method=methods['run_unified_case']
    if '_run_unified_case' in methods:
        body=run_method.body
        scoped=(len(body)==1 and isinstance(body[0],ast.With) and len(body[0].items)==1 and
            isinstance(body[0].items[0].context_expr,ast.Call) and
            ast.unparse(body[0].items[0].context_expr.func)=='_MACHINE_CONTEXT._RAW.extraction_epoch' and
            len(body[0].body)==1 and isinstance(body[0].body[0],ast.Return) and
            isinstance(body[0].body[0].value,ast.Call) and
            ast.unparse(body[0].body[0].value)=='_run_unified_case(case, services=services, public_law=public_law, review_branches=review_branches, proof_receipts=proof_receipts)')
        if not scoped:raise AssertionError('raw source observation and shared public entry not actually wired')
        run_method=methods['_run_unified_case']
        review_branch = run_method.body[-3]
        if not (isinstance(review_branch, ast.If)
                and ast.unparse(review_branch.test) == "review_branches or proof_receipts is not None"
                and len(review_branch.body) == 1 and isinstance(review_branch.body[0], ast.Assign)
                and ast.unparse(review_branch.body[0].targets[0]) == "result['branch_review']"
                and ast.unparse(review_branch.body[0].value) ==
                    "_load('branch_replay').review({'claimant_terminal_delivery': claimant_delivery, **result}, proof_receipts)"):
            raise AssertionError('branch replay detached from validated terminal')
        service_branch=run_method.body[-2]
        if not isinstance(service_branch,ast.If) or ast.unparse(service_branch.test)!='services' or not any(isinstance(n,ast.Assign) and ast.unparse(n.targets[0]) == "claimant_delivery['external_service_results']"
                   and ast.unparse(n.value) == "_load('auxiliary_services').collect(services, public_law, len(claimant_delivery['full_zero_root_action_ids']))"
                   for n in service_branch.body):
            raise AssertionError('auxiliary service return detached from terminal')
    called = {n.attr for n in ast.walk(run_method) if isinstance(n, ast.Attribute)}
    if not {'run_unified_case', 'bind_shared_responsibility', 'verify_core_zero', 'reverse_verify'} <= called | {
            n.id for n in ast.walk(run_method) if isinstance(n, ast.Name)}:
        raise AssertionError('shared run entry is not actually wired')
    # Formal release wiring must not lose the actual Xiantian dynamic
    # calculation or replace it by a detached terminal note.
    run_nodes=list(ast.walk(run_method))
    validator_nodes=list(ast.walk(methods['validate_claimant_terminal_delivery']))
    if '_validate_claimant_terminal_delivery' in methods:
        if not any(isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='_validate_claimant_terminal_delivery' for n in validator_nodes):
            raise AssertionError('public source-scope verifier does not call mandatory substantive validator')
        validator_nodes+=list(ast.walk(methods['_validate_claimant_terminal_delivery']))
    def calls(nodes, owner, member):
        return any(isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute)
                   and isinstance(n.func.value,ast.Name) and n.func.value.id==owner
                   and n.func.attr==member for n in nodes)
    conductor=ast.parse((root/'scripts/xiantian_conductor.py').read_text(encoding='utf-8'))
    build=next(x for x in conductor.body if isinstance(x,ast.FunctionDef) and x.name=='build')
    if not all(calls(ast.walk(build),'_PERSPECTIVE',fn) for fn in ('attach','route_feedback')):
        raise AssertionError('Actor perspectives missing from controller replay')
    if not calls(ast.walk(build),'_OPERANDS','apply'):
        raise AssertionError('Xiantian branch operand calculation missing from main build')
    traced_conductor_call=any(isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and isinstance(n.func.value,ast.Name) and n.func.value.id=='downstream_trace' and n.func.attr=='call_unprofiled' and n.args and isinstance(n.args[0],ast.Attribute) and isinstance(n.args[0].value,ast.Name) and n.args[0].value.id=='_XIANTIAN' and n.args[0].attr=='build' for n in run_nodes)
    if not (calls(run_nodes,'_XIANTIAN','Controller') and calls(run_nodes,'controller','call')
            and traced_conductor_call and calls(validator_nodes,'_XIANTIAN','validate')):
        raise AssertionError('Xiantian dynamic main entry or mandatory terminal validation missing')
    for fname in ('dossier_responsibility_review','docket_intake'):
        tree=ast.parse((root/'scripts'/f'{fname}.py').read_text(encoding='utf-8'))
        if not {'dynamic_models','dynamic_calculate'} <= {x.name for x in tree.body if isinstance(x,ast.FunctionDef)}:
            raise AssertionError('Xiantian fine provider adapter missing:'+fname)
    schema=json.loads((root/'contracts/claimant-substantive-delivery.schema.json').read_text(encoding='utf-8'))
    if 'xiantian_dynamic_conduction' not in schema.get('required',[]):
        raise AssertionError('Xiantian terminal contract is not mandatory')
    dynamic_schema=schema.get('properties',{}).get('xiantian_dynamic_conduction',{})
    weight_schema=dynamic_schema.get('properties',{}).get('dependency_weight_contract',{})
    model_schema=dynamic_schema.get('properties',{}).get('models',{}).get('items',{})
    transition_schema=model_schema.get('properties',{}).get('transitions',{}).get('items',{})
    weight_required={'contract_id','policy','units','legacy_weight_compartments',
                     'unweighted_branch_inventory','model_summaries','rule_sha256','proposition_review'}
    weight_policy=weight_schema.get('properties',{}).get('policy',{})
    policy_required={'decision_owner','selected_branch_id','no_strength_guilt_or_win_probability',
                     'no_cross_unit_aggregation','unknown_is_not_zero','not_zero_sum'}
    if not ('dependency_weight_contract' in dynamic_schema.get('required',[]) and
            'dependency_weight_graph' in model_schema.get('required',[]) and
            'influence_weight_trace' in transition_schema.get('required',[]) and
            weight_required <= set(weight_schema.get('required',[])) and
            weight_schema.get('properties',{}).get('contract_id',{}).get('const') == 'JWZ_XIANTIAN_DEPENDENCY_WEIGHT_V1' and
            policy_required <= set(weight_policy.get('required',[]))):
        raise AssertionError('Xiantian dependency weight terminal contract not mandatory')
    conductor_path=root/'scripts/xiantian_conductor.py'
    conductor=ast.parse(conductor_path.read_text(encoding='utf-8'))
    conductor_methods={n.name:n for n in conductor.body if isinstance(n,ast.FunctionDef)}
    weight_identified=any(isinstance(n,ast.Import) and any(
        item.name=='xiantian_dependency_weights' and item.asname=='_WEIGHTS' for item in n.names
    ) for n in ast.walk(conductor))
    build_nodes=list(ast.walk(conductor_methods['build'])) if 'build' in conductor_methods else []
    explore_nodes=list(ast.walk(conductor_methods['_explore'])) if '_explore' in conductor_methods else []
    validator=list(ast.walk(conductor_methods['validate'])) if 'validate' in conductor_methods else []
    if not (weight_identified and
            all(calls(explore_nodes,'_WEIGHTS',member) for member in
                ('graph','provider_input','state_indicators','transition')) and
            calls(build_nodes,'_WEIGHTS','contract') and
            any(isinstance(n,ast.Constant) and n.value=='dependency_weight_contract' for n in build_nodes) and
            any(isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='build' for n in validator)):
        raise AssertionError('Xiantian dependency weight runtime or whole-contract validation not wired')
    # Cause-specific state identity and source-confirmed composition must
    # remain in the same entry/build and whole-terminal validation path.
    balance_schema=dynamic_schema.get('properties',{}).get('same_conductor_balance_and_cross_scope',{})
    balance_properties=balance_schema.get('properties',{})
    true_fields={'same_original_ledger_and_state_scheduler',
        'global_equilibrium_or_legal_termination_not_inferred_from_zero',
        'unknown_or_unlinked_scope_not_closed','observation_without_typed_dependency_retained_unknown',
        'all_activities_and_legal_effects_separate_from_zero_measurement',
        'real_world_all_possible_paths_not_exhausted'}
    balance_required=true_fields | {'contract_id','connection_audit','lifecycle_model_ids',
        'joint_model_ids','decision_owner','selected_branch_id','user_judgment'}
    connection=balance_properties.get('connection_audit',{})
    connection_true={'unmatched_or_conflicting_original_models_preserved',
                     'no_link_inferred_from_same_case','no_automatic_external_action'}
    connection_required=connection_true | {'candidate_connections','composed_model_ids','replaced_component_ids'}
    state_schema=model_schema.get('properties',{}).get('states',{}).get('items',{})
    state_properties=state_schema.get('properties',{})
    transition_properties=transition_schema.get('properties',{})
    if not ('same_conductor_balance_and_cross_scope' in dynamic_schema.get('required',[]) and
            balance_required <= set(balance_schema.get('required',[])) and
            all(balance_properties.get(f,{}).get('const') is True for f in true_fields) and
            balance_properties.get('contract_id',{}).get('const')=='JWZ_SAME_XIANTIAN_DYNAMIC_BALANCE_V1' and
            balance_properties.get('decision_owner',{}).get('const')=='USER' and
            all(balance_properties.get(f,{}).get('type')=='null' for f in ('selected_branch_id','user_judgment')) and
            connection_required <= set(connection.get('required',[])) and
            all(connection.get('properties',{}).get(f,{}).get('const') is True for f in connection_true) and
            {'active_causal_provenance','active_causal_provenance_sha256'} <= set(state_schema.get('required',[])) and
            state_properties.get('active_causal_provenance',{}).get('type')=='object' and
            state_properties.get('active_causal_provenance_sha256',{}).get('$ref')=='#/$defs/sha256' and
            'target_active_causal_provenance_sha256' in transition_schema.get('required',[]) and
            transition_properties.get('target_active_causal_provenance_sha256',{}).get('$ref')=='#/$defs/sha256'):
        raise AssertionError('Xiantian same-conductor cause/balance terminal contract not mandatory')
    imports={(item.name,item.asname) for n in ast.walk(conductor) if isinstance(n,ast.Import) for item in n.names}
    def calculator_binding(nodes, key, alias):
        return any(isinstance(n,ast.Assign) and isinstance(n.value,ast.Attribute) and
                   isinstance(n.value.value,ast.Name) and n.value.value.id==alias and
                   n.value.attr=='dynamic_calculate' and any(isinstance(t,ast.Subscript) and
                       isinstance(t.value,ast.Name) and t.value.id=='calculators' and
                       isinstance(t.slice,ast.Constant) and t.slice.value==key for t in n.targets)
                   for n in nodes)
    def named_call(nodes, name):
        return any(isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id==name for n in nodes)
    def literal_fields(nodes, fields):
        return fields <= {n.value for n in nodes if isinstance(n,ast.Constant) and isinstance(n.value,str)}
    if not ({('xiantian_lifecycle','_LIFECYCLE'),('xiantian_composition','_COMPOSITION')} <= imports and
            calls(build_nodes,'_LIFECYCLE','dynamic_models') and calls(build_nodes,'_COMPOSITION','compose') and
            calculator_binding(build_nodes,'LIFECYCLE','_LIFECYCLE') and
            calculator_binding(build_nodes,'COMPOSITE','_COMPOSITION') and named_call(build_nodes,'_explore') and
            literal_fields(build_nodes,{'same_conductor_balance_and_cross_scope','JWZ_SAME_XIANTIAN_DYNAMIC_BALANCE_V1'}) and
            all(named_call(explore_nodes,name) for name in ('initial_history','next_history','run_provider','state')) and
            literal_fields(explore_nodes,{'history_sensitive_dimension_ids','active_causal_provenance',
                'active_causal_provenance_sha256','target_active_causal_provenance_sha256'}) and
            named_call(validator,'build')):
        raise AssertionError('Xiantian same-conductor lifecycle, composition or history runtime not wired')
    for fname, expected in (('xiantian_lifecycle',{'dynamic_models','dynamic_calculate'}),
                            ('xiantian_composition',{'compose','dynamic_calculate'})):
        tree=ast.parse((root/'scripts'/f'{fname}.py').read_text(encoding='utf-8'))
        if not expected <= {x.name for x in tree.body if isinstance(x,ast.FunctionDef)}:
            raise AssertionError('Xiantian same-conductor provider missing:'+fname)
    # Same Xiantian mother structure supplies the real initial branching and
    # provider inputs, then detects changes on the graph just explored. The
    # existing full-terminal rebuilding remains the definitive integrity test.
    geometry_schema=model_schema.get('properties',{}).get('route_hierarchy',{})
    graph_balance_schema=model_schema.get('properties',{}).get('dynamic_balance_detection',{})
    route_change_schema=transition_properties.get('route_hierarchy_change',{})
    system_detection_schema=dynamic_schema.get('properties',{}).get('route_system_detection',{})
    if not ('route_system_detection' in dynamic_schema.get('required',[]) and
            {'route_hierarchy','dynamic_balance_detection'} <= set(model_schema.get('required',[])) and
            'prefix_state_codes' in state_schema.get('required',[]) and
            'route_hierarchy_change' in transition_schema.get('required',[]) and
            {'provider_declared_read_positions','observed_prefix_layers','six_bit_views_of_observed_prefixes',
             'route_links_by_first_divergent_layer'} <= set(geometry_schema.get('required',[])) and
            geometry_schema.get('properties',{}).get('contract_id',{}).get('const')=='XIANTIAN_REGISTERED_ROUTE_GEOMETRY_V1' and
            route_change_schema.get('properties',{}).get('contract_id',{}).get('const')=='XIANTIAN_REGISTERED_ROUTE_GEOMETRY_V1' and
            {'transition_classifications','state_classifications','strongly_connected_components',
             'conditional_graph_classification','coverage'} <= set(graph_balance_schema.get('required',[])) and
            graph_balance_schema.get('properties',{}).get('contract_id',{}).get('const')=='JWZ_XIANTIAN_ROUTE_BALANCE_V1' and
            system_detection_schema.get('properties',{}).get('contract_id',{}).get('const')=='JWZ_XIANTIAN_ROUTE_SYSTEM_DETECTION_V1' and
            system_detection_schema.get('properties',{}).get('global_real_world_balance_proven',{}).get('const') is False and
            all(system_detection_schema.get('properties',{}).get(f,{}).get('type')=='null' for f in ('selected_branch_id','user_judgment'))):
        raise AssertionError('Xiantian ordered route hierarchy and actual graph detection terminal contract not mandatory')
    if not ({('xiantian_route_geometry','_ROUTES'),('xiantian_route_balance','_ROUTE_BALANCE')} <= imports and
            calls(list(ast.walk(conductor_methods['generation'])),'_ROUTES','children') and
            calls(list(ast.walk(conductor_methods['_initial_values'])),'_ROUTES','children') and
            calls(explore_nodes,'_ROUTES','RouteGeometry') and
            all(calls(explore_nodes,'route_geometry',m) for m in ('project','provider_values','transition','summary')) and
            calls(explore_nodes,'_ROUTE_BALANCE','analyze') and
            named_call(build_nodes,'_route_system_detection') and
            literal_fields(explore_nodes,{'route_hierarchy','route_hierarchy_change','dynamic_balance_detection','prefix_state_codes'}) and
            literal_fields(build_nodes,{'route_system_detection'}) and named_call(validator,'build')):
        raise AssertionError('Xiantian mother structure is not driving the same provider graph and balance detection')
    # Real downstream review, actual backend call receipt, and source-bound
    # per-branch delivery are mandatory; not assessment scores or verdicts.
    branch_functions={n.name:list(ast.walk(n)) for n in ast.parse(
        (root/'scripts'/'downstream_branch_basis.py').read_text(encoding='utf-8')).body
        if isinstance(n,ast.FunctionDef)}
    branch_build=branch_functions.get('_build',[])
    if not ({'downstream_provider_trace','downstream_branch_basis'} <= set(schema.get('required',[])) and
            {'source_forensic_units','professional_skill_graph','skill_conduction'} <=
                set(schema['properties']['downstream_branch_basis']['required']) and
            all(calls(branch_build,owner,'build') for owner in
                ('source_forensic_units','professional_skill_graph','skill_conduction')) and
            all(named_call(branch_functions.get(fn,[]),'_build') for fn in ('build','validate')) and
            'downstream_route_delivery_index' in dynamic_schema.get('required',[]) and
            {'downstream_condition_reviews','downstream_review_receipt'} <= set(state_schema.get('required',[])) and
            'downstream_review_changes' in transition_schema.get('required',[]) and
            calls(run_nodes,'_DOWNSTREAM_TRACE','ProviderTrace') and
            calls(list(ast.walk(methods['_dossier_prepare'])),'downstream_trace','activate') and
            calls(run_nodes,'downstream_trace','receipt') and calls(run_nodes,'_DOWNSTREAM_BASIS','build') and
            calls(branch_functions.get('validate',[]),'trace','validate_receipt') and calls(validator_nodes,'_DOWNSTREAM_BASIS','validate') and
            calls(build_nodes,'_DOWNSTREAM_ROUTES','bind') and calls(build_nodes,'_DOWNSTREAM_ROUTES','index') and
            calls(explore_nodes,'_DOWNSTREAM_ROUTES','calculate') and calls(explore_nodes,'_DOWNSTREAM_ROUTES','changes') and
            literal_fields(explore_nodes,{'downstream_condition_reviews','downstream_review_receipt','downstream_review_changes'})):
        raise AssertionError('Downstream actual provider receipt, conditional route or every-branch basis not mandatory')
    # Exact repair hooks: run the optional native byte adapter inside the one
    # full-source intake, and run evidence/procedure feedback inside the same
    # Xiantian provider graph. These are engineering checks, never merits gates.
    raw_intake_nodes=list(ast.walk(methods['_register_all_supplied_materials']))
    if not calls(raw_intake_nodes,'_MACHINE_CONTEXT','prepare_raw_item'):
        raise AssertionError('EXPLICIT_ORIGINAL_BYTE_MACHINE_INTAKE_NOT_WIRED')
    machine_ast=ast.parse((root/'scripts'/'machine_context_corpus.py').read_text(encoding='utf-8'))
    machine_funcs={n.name:n for n in machine_ast.body if isinstance(n,ast.FunctionDef)}
    if not ('prepare_raw_item' in machine_funcs and '_doc_projection' in machine_funcs and
            calls(list(ast.walk(machine_funcs['prepare_raw_item'])),'_RAW','prepare') and
            calls(list(ast.walk(machine_funcs['_doc_projection'])),'_RAW','checked_receipt')):
        raise AssertionError('NATIVE_INPUT_SOURCE_BYTES_REPLAY_NOT_CONNECTED')
    if (('xiantian_evidence_feedback','_EVIDENCE_FEEDBACK') not in imports or
            not calls(build_nodes,'_EVIDENCE_FEEDBACK','dynamic_models') or
            not calculator_binding(build_nodes,'EVIDENCE_FEEDBACK','_EVIDENCE_FEEDBACK')):
        raise AssertionError('Xiantian exact original-action feedback is detached from the real dynamic graph')
    # The law-name reverse root is mandatory. This validates engineering
    # provenance and preservation, not an additional merits or choice standard.
    if not ('constitutional_authority_reverse' in schema.get('required',[]) and
            calls(run_nodes,'_CONSTITUTIONAL','build_terminal_reverse') and calls(validator_nodes,'_CONSTITUTIONAL','validate_terminal_reverse')):
        raise AssertionError('Constitutional tree reverse lookup absent from actual terminal entry')
    const_tree=json.loads((root/'rules/authority_universe.json').read_text(encoding='utf-8'))['law_source_tree']
    manifest=const_tree.get('operative_basis_catalog') or {}; const_path=root/'rules/constitutional_authority_index.json'
    if manifest.get('resource')!='rules/constitutional_authority_index.json' or manifest.get('no_full_statutes_in_source') is not True or not const_path.is_file():
        raise AssertionError('Constitutional lightweight catalog missing from actual law tree')
    import hashlib
    if hashlib.sha256(const_path.read_bytes()).hexdigest()!=manifest.get('sha256'):
        raise AssertionError('Constitutional lightweight catalog source hash changed')
    law=json.loads((root/'rules/choice_chain_law.json').read_text(encoding='utf-8'))
    order=law.get('pdf_structural_order') or {}
    if len(order.get('stages') or [])!=13 or order['stages'][5]['source_heading']!='六' or order['stages'][6]['source_heading']!='六':
        raise AssertionError('PDF original positional dependency contract missing/number re-indexed')
    norm_rules=law.get('fact_conditioned_relief_rules') or {}
    w=norm_rules.get('parasitic_weight_contract') or {}
    ids={r.get('id') for r in norm_rules.get('rules') or []}
    required_conjuncts={
       'MILITARY_AIRPORT_PARTIAL_ADMIN_DUTY_TO_JUDICIAL_PUBLIC_INTEREST',
       'FORGED_SOLDIER_ID_TO_EVADE_CIVIL_LIMIT_WITH_SEPARATE_CRIMINAL_REVIEW',
       'REAL_ACTIVE_SOLDIER_CIVIL_INJURY_MILITARY_PROCURACY_SUPPORT_LAWSUIT',
       'EXECUTION_TRANSFER_WITH_GOV_ASSISTANCE_AND_COURT_INACTION_PARALLEL_REMEDY'}
    if not required_conjuncts <= ids or not w.get('no_source_multiplication'):
        raise AssertionError('parasitic military-judicial factual rule and source-weight contract missing')
    for row in norm_rules.get('rules') or []:
        if row.get('id') in required_conjuncts and not row.get('required_actor_role_conjunctions'):
            raise AssertionError('military-judicial fact rule detached from exact human status')
    if 'source_actor_roles_for_military_gate' not in (root/'scripts/live_engine.py').read_text(encoding='utf-8'):
        raise AssertionError('six military review pathways reverted to whole-case role broadcast')
    core_text=(root/'scripts/choice_chain_core.py').read_text(encoding='utf-8')
    core_tree=ast.parse(core_text)
    names={x.name for x in core_tree.body if isinstance(x,ast.FunctionDef)}
    if not {'_pdf_ordered_derivation','_validate_pdf_ordered_derivation','run_unified_case','validate'} <= names:
        raise AssertionError('PDF sequential implementation was left in skill text only')
    original_runner=next(x for x in core_tree.body if isinstance(x,ast.FunctionDef) and x.name=='run_unified_case')
    called={x.id for x in ast.walk(original_runner) if isinstance(x,ast.Name)}
    if '_pdf_ordered_derivation' not in called:
        raise AssertionError('PDF strict dependency graph is not connected to the original core')
    # Pending or proprietary user cases are for live analysis, NEVER regression.
    if (root/'tests/test_realcase_nerve_conduction.py').exists():
        raise AssertionError('unfinished user case test entry remains')
    if not (root/'tests/test_guiding_complex_cross_liability.py').is_file():
        raise AssertionError('finalized guiding-case regression suite missing')
    forbidden=re.compile(r'jwz_case_validation|case_input_v121|pending_private_case_fixture')
    for case_test in (root/'tests').glob('test_*.py'):
        if forbidden.search(case_test.read_text(encoding='utf-8')):
            raise AssertionError('user unfinished case referenced in release tests: '+case_test.name)
    for p in ('scripts/choice_chain_core.py','scripts/continuity_conductor.py','scripts/responsibility_contract.py'):
        ast.parse((root / p).read_text(encoding='utf-8'), filename=p)
    return {'passed': True, 'version': a['version'], 'required_count': len(REQUIRED),
            'core_zero_gate': 'verify_core_zero',
            'scope': 'static-wiring-only; full runtime tests required separately'}


def main() -> None:
    p = argparse.ArgumentParser(description='Refuse stale-device, missing-file, untested published releases')
    p.add_argument('--root', required=True, type=Path)
    p.add_argument('--compare-snapshot', type=Path)
    p.add_argument('--write-snapshot', type=Path)
    p.add_argument('--entry-check', action='store_true')
    p.add_argument('--inventory', type=Path)
    arg = p.parse_args()
    state = snapshot(arg.root)
    result = {'snapshot_file_count': state['file_count']}
    if arg.entry_check:
        result['wiring'] = assert_entry_wiring(arg.root)
    if arg.compare_snapshot:
        old = json.loads(arg.compare_snapshot.read_text(encoding='utf-8'))
        result['comparison'] = compare(state, old)
        if not result['comparison']['equal']:
            print(json.dumps(result, ensure_ascii=False, indent=2))
            raise SystemExit(2)
    if arg.inventory:
        external=json.loads(arg.inventory.read_text(encoding='utf-8'))
        result['source_integrity']=verify(arg.root,external)
        if not result['source_integrity']['passed']:
            print(json.dumps(result,ensure_ascii=False,indent=2))
            raise SystemExit(2)
    if arg.write_snapshot:
        arg.write_snapshot.write_text(json.dumps(state, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
