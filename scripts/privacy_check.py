"""Scan release text files for obvious private identifiers before publishing."""

from pathlib import Path
import json
import re
import sys


root = Path(__file__).resolve().parents[1]
# Keep the legacy families and cover the same complete type registry as intake.
docket_codes=json.loads((root/'rules/docket_procedure_registry.json').read_text(encoding='utf-8'))['codes']
case_starts=''.join(sorted(set('民刑行执知商赔清破辖')|{code[0] for code in docket_codes}))
patterns = {
    "email": r"(?<![\w@])[\w.+%-]+@[\w.-]+\.[A-Za-z]{2,}",
    "phone": r"(?<!\d)1[3-9]\d{9}(?!\d)",
    "identity": r"(?<!\d)\d{6}(?:19|20)\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])\d{3}[\dXx](?!\d)",
    "case_number": (r"[（(]\s*(?:19|20)\d{2}\s*[)）]\s*(?:最高法|[京津沪渝冀豫云辽黑湘皖鲁新苏浙赣鄂桂甘晋蒙内陕吉闽贵粤青藏川宁琼兵军])"
                    r"\s*\d{0,4}\s*["+re.escape(case_starts)+r"](?:\s*[\u3400-\u9fff]){0,7}\s*\d+\s*号"),
    "secret": r"-----BEGIN [A-Z ]*PRIVATE KEY-----|github_pat_[A-Za-z0-9_]{25,}|gh[pousr]_[A-Za-z0-9]{25,}|AIza[A-Za-z0-9_-]{35}|AKIA[A-Z0-9]{16}",
    "legacy_brand": "star" + r"[\s._-]*" + "via" + r"[\s._-]*" + "global",
}
compiled = {name: re.compile(pattern, re.I) for name, pattern in patterns.items()}
allowed = {".py", ".json", ".md", ".txt", ".svg", ".yml"}
findings = []
file_count = 0

for file_path in sorted(root.rglob("*")):
    if ".git" in file_path.parts or file_path.is_dir():
        continue
    path = file_path.relative_to(root).as_posix()
    file_count += 1
    if file_path.is_symlink() or (file_path.suffix not in allowed and file_path.name not in {"LICENSE", ".gitignore", ".mcp.json"}):
        findings.append((path, 0, "unexpected file type"))
        continue
    try:
        content = file_path.read_text(encoding="utf-8")
    except (UnicodeError, OSError):
        findings.append((path, 0, "unreadable text"))
        continue
    for line_number, line in enumerate(content.splitlines(), 1):
        phone_text=line
        if path=="rules/constitutional_authority_index.json":
            # This specific lightweight index stores independently verified
            # SHA256 values. Numeric runs inside a schema-named, exact 64-hex
            # fingerprint are not phone numbers; still scan all URLs, metadata,
            # arbitrary JSON values, and all non-phone patterns as before.
            phone_text=re.sub(r'("(?:article_sha256|compact_article_sha256|raw_sha256)"\s*:\s*")[a-f0-9]{64}(?=")',r'\1<VERIFIED_HEX_FINGERPRINT>',line)
        for name, pattern in compiled.items():
            if pattern.search(phone_text if name=="phone" else line):
                findings.append((path, line_number, name))

metadata = json.loads((root / "rules/public_facing_metadata_frozen.json").read_text(encoding="utf-8"))
readme = (root / "README.md").read_text(encoding="utf-8")
frozen = [
    "# " + metadata["displayName"],
    metadata["shortDescription"],
    metadata["longDescription"],
    metadata["capabilities"][0],
    metadata["defaultPrompt"],
    "Maintained by AstraWei Open Source (aster-prog) · [https://astrawei.com](https://astrawei.com/?utm_source=github&utm_medium=referral&utm_campaign=jianwei_v1151&utm_content=readme_maintainer)\n\nReleased for free public use under the MIT License.",
]
for phrase in frozen:
    if phrase not in readme:
        findings.append(("README.md", 0, "frozen public text missing"))

for path, line_number, name in findings:
    print(f"{path}:{line_number}: {name}")
print(f"Audited {file_count} files; findings: {len(findings)}")
sys.exit(bool(findings))
