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
from pathlib import Path
import tarfile
import zipfile

REQUIRED = (
    'scripts/choice_chain_core.py', 'scripts/continuity_conductor.py',
    'scripts/responsibility_contract.py', 'scripts/litigation_core.py',
    'scripts/live_engine.py', 'skills/case-issue-engine/SKILL.md',
    'plugin.json', '.codex-plugin/plugin.json',
    'contracts/claimant-substantive-delivery.schema.json',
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
    called = {n.attr for n in ast.walk(methods['run_unified_case']) if isinstance(n, ast.Attribute)}
    if not {'run_unified_case', 'bind_shared_responsibility', 'verify_core_zero', 'reverse_verify'} <= called | {
            n.id for n in ast.walk(methods['run_unified_case']) if isinstance(n, ast.Name)}:
        raise AssertionError('shared run entry is not actually wired')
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
    import re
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
