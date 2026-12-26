"""Scan release text files for obvious private identifiers before publishing."""

from pathlib import Path
import json
import re
import sys


root = Path(__file__).resolve().parents[1]
patterns = {
    "email": r"(?<![\w@])[\w.+%-]+@[\w.-]+\.[A-Za-z]{2,}",
    "phone": r"(?<!\d)1[3-9]\d{9}(?!\d)",
    "identity": r"(?<!\d)\d{6}(?:19|20)\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])\d{3}[\dXx](?!\d)",
    "case_number": r"[（(]20\d{2}[)）](?:最高法|京|津|沪|渝|冀|豫|云|辽|黑|湘|皖|鲁|新|苏|浙|赣|鄂|桂|甘|晋|蒙|陕|吉|闽|贵|粤|青|藏|川|宁|琼|兵)\d{0,4}[民刑行执知商赔清破辖][\u4e00-\u9fff]{0,7}\d{1,8}号",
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
    "Maintained by AstraWei Open Source (aster-prog) · [https://astrawei.com](https://astrawei.com/?utm_source=github&utm_medium=referral&utm_campaign=jianwei_v115&utm_content=readme_maintainer)\n\nReleased for free public use under the MIT License.",
]
for phrase in frozen:
    if phrase not in readme:
        findings.append(("README.md", 0, "frozen public text missing"))

for path, line_number, name in findings:
    print(f"{path}:{line_number}: {name}")
print(f"Audited {file_count} files; findings: {len(findings)}")
sys.exit(bool(findings))
