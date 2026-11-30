"""Strict plugin release/source-parity gate, replacing obsolete toy six-assert gate.

Run against a COMPLETE extracted production bundle, never a patch overlay.
A manifest is an externally observed production file inventory, not generated
from the same local folder being checked (which would be circular validation).

  python tests/validate_engine.py --root . --inventory /path/remote_inventory.json

Exit 2 when source files are missing, unexpected or altered (including equal-size
content drift). Independently observed online SHA-256 values are mandatory.
This gate does NOT decide criminal/civil merits or stand in for full provider tests.
"""
from __future__ import annotations
import argparse
import ast
from hashlib import sha256
import json
import sys
from pathlib import Path

ENTRY = 'scripts/continuity_conductor.py'
REQUIRED = {
    ENTRY, 'scripts/choice_chain_core.py', 'scripts/role_sanction_feedback.py',
    'schemas/continuity_conduction.schema.json', 'scripts/responsibility_contract.py', 'scripts/litigation_core.py',
    'scripts/procedural_foundation_audit.py', 'scripts/procedure_evidence_engine.py',
    'scripts/role_duty_engine.py', 'scripts/foreign_litigation.py',
    'rules/core_rules.json', 'rules/choice_chain_law.json', 'rules/authority_universe.json',
    'scripts/authority_universe.py',
    'schemas/preissue_choice.schema.json', 'plugin.json', '.codex-plugin/plugin.json',
    'skills/case-issue-engine/SKILL.md', 'skills/parallel-governance-linker/SKILL.md',
}
IGNORED = {'__pycache__', '.git', '.pytest_cache', '.ruff_cache'}


def inventory(root: Path) -> dict[str, int]:
    return {p.relative_to(root).as_posix(): p.stat().st_size for p in root.rglob('*')
            if p.is_file() and not any(part in IGNORED for part in p.relative_to(root).parts)
            and p.suffix not in ('.pyc', '.pyo')}


def verify(root: Path, remote: dict | None, *, structural_only=False) -> dict:
    files = inventory(root)
    errors = []
    missing_required = sorted(REQUIRED - set(files))
    if missing_required:
        errors.append('MISSING_REQUIRED_MODULES: '+','.join(missing_required))
    try:
        main = json.loads((root / 'plugin.json').read_text(encoding='utf8'))
        codex = json.loads((root / '.codex-plugin/plugin.json').read_text(encoding='utf8'))
        if main['version'] != codex['version']:
            errors.append('VERSION_MISMATCH')
        primary = main['extensions']['com.openai']['interface']
        secondary = codex['interface']
        for key in ('displayName','shortDescription','longDescription','developerName',
                    'category','capabilities','defaultPrompt'):
            if primary.get(key) != secondary.get(key):
                errors.append('INTERFACE_MISMATCH:'+key)
        for key in ('name','version','description','author','keywords'):
            if main.get(key) != codex.get(key):
                errors.append('MANIFEST_METADATA_MISMATCH:'+key)
    except (OSError, KeyError, json.JSONDecodeError) as exc:
        errors.append('MANIFEST_UNREADABLE: '+str(exc))
    for filename in sorted(files):
        p = root / filename
        if p.suffix == '.py':
            try: ast.parse(p.read_text(encoding='utf8'),filename=filename)
            except (SyntaxError, UnicodeError) as exc:
                errors.append('SYNTAX: '+filename+':'+str(exc))
        elif p.suffix == '.json':
            try: json.loads(p.read_text(encoding='utf8'))
            except (json.JSONDecodeError, UnicodeError) as exc:
                errors.append('INVALID_JSON: '+filename+':'+str(exc))
    for filename in files:
        if filename.startswith('skills/') and filename.endswith('/SKILL.md'):
            text = (root / filename).read_text(encoding='utf8')
            if 'only global controller remains `scripts/responsibility_contract.py`' in text.lower():
                errors.append('STALE_PUBLIC_CONTROLLER: '+filename)
            if 'python scripts/foreign_litigation.py --input' in text:
                errors.append('BYPASS_PUBLIC_CONTROLLER: '+filename)
    if remote is None and not structural_only:
        errors.append('REMOTE_FILE_INVENTORY_REQUIRED: no source-parity proof')
    if remote is not None:
        remote_files = remote.get('files')
        if not isinstance(remote_files, dict):
            errors.append('INVALID_REMOTE_INVENTORY')
        else:
            missing = sorted(set(remote_files)-set(files))
            extra = sorted(set(files)-set(remote_files))
            size_changed = sorted(k for k in set(remote_files)&set(files)
                                  if isinstance(remote_files[k], int) and files[k] != remote_files[k])
            if missing: errors.append(f'MISSING_REMOTE_FILES({len(missing)}): '+','.join(missing[:12]))
            if extra: errors.append(f'UNEXPECTED_LOCAL_FILES({len(extra)}): '+','.join(extra[:12]))
            if size_changed: errors.append(f'DRIFTED_FILE_BYTES({len(size_changed)}): '+','.join(size_changed[:12]))
            # Same byte count is not content identity: independently fetch and
            # hash every online source before claiming full production parity.
            remote_sha256 = remote.get('sha256')
            if not isinstance(remote_sha256, dict) or set(remote_sha256) != set(remote_files):
                errors.append('REMOTE_SHA256_REQUIRED: complete observed source checksums are missing')
            else:
                hash_changed = sorted(p for p in set(files) & set(remote_sha256)
                    if sha256((root/p).read_bytes()).hexdigest() != remote_sha256[p])
                if hash_changed:
                    errors.append(f'DRIFTED_FILE_SHA256({len(hash_changed)}): '+','.join(hash_changed[:12]))
            if remote.get('version') != (main.get('version') if 'main' in locals() else None):
                errors.append('REMOTE_RELEASE_VERSION_MISMATCH')
            if remote.get('release_id') is None:
                errors.append('REMOTE_RELEASE_ID_MISSING')
    return {'passed': not errors, 'version': main.get('version') if 'main' in locals() else None,
            'local_file_count':len(files), 'remote_file_count':len(remote.get('files',{})) if remote else None,
            'missing_required':missing_required, 'errors':errors,
            'source_parity_verified':remote is not None and not errors}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1])
    parser.add_argument('--inventory',type=Path)
    parser.add_argument('--structural-only',action='store_true')
    a = parser.parse_args()
    remote=json.loads(a.inventory.read_text(encoding='utf8')) if a.inventory else None
    report=verify(a.root,remote,structural_only=a.structural_only)
    print(json.dumps(report,ensure_ascii=False,indent=2))
    return 0 if report['passed'] else 2


if __name__=='__main__':sys.exit(main())
