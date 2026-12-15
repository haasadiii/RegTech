"""Minimal, dependency-free secret scanner for this repository (exit 1 on findings).

Scans tracked text files for common credential formats and high-entropy assignments to
secret-like names. It is a CI guard-rail, not a replacement for a dedicated scanner
(e.g. gitleaks / trufflehog), which can be run additionally where available.
"""

from __future__ import annotations

import math
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATTERNS = {
    "AWS access key": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "GitHub token": re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b"),
    "Slack token": re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}"),
    "Google API key": re.compile(r"\bAIza[0-9A-Za-z_\-]{35}\b"),
    "Anthropic/OpenAI-style key": re.compile(r"\bsk-(ant-)?[A-Za-z0-9_\-]{20,}"),
    "Private key block": re.compile(r"-----BEGIN (RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"),
    "JWT": re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"),
    "Password in URL": re.compile(r"[a-z]+://[^/\s:@]+:[^/\s:@]{6,}@"),
}
ASSIGN = re.compile(
    r"(?i)\b(password|passwd|secret|api[_-]?key|token|access[_-]?key)\b\s*[:=]\s*['\"]([^'\"\s]{12,})['\"]"
)
SKIP_SUFFIX = {".png", ".jpg", ".jpeg", ".pdf", ".xlsx", ".zip", ".db", ".ico", ".woff", ".woff2", ".ttf"}


def entropy(s: str) -> float:
    return -sum((s.count(c) / len(s)) * math.log2(s.count(c) / len(s)) for c in set(s))


def files() -> list[Path]:
    try:
        out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()  # noqa: S603,S607
        return [ROOT / f for f in out]
    except Exception:  # noqa: BLE001  (no git: scan the tree)
        return [p for p in ROOT.rglob("*") if p.is_file() and ".git" not in p.parts and "var" not in p.parts]


def main() -> int:
    findings, scanned = [], 0
    for p in files():
        if p.suffix.lower() in SKIP_SUFFIX or not p.is_file() or p.stat().st_size > 2_000_000:
            continue
        try:
            text = p.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        scanned += 1
        for n, line in enumerate(text.splitlines(), 1):
            for name, rx in PATTERNS.items():
                if rx.search(line):
                    findings.append((p.relative_to(ROOT), n, name))
            m = ASSIGN.search(line)
            if m and entropy(m.group(2)) > 3.5:
                findings.append((p.relative_to(ROOT), n, f"high-entropy value assigned to '{m.group(1)}'"))
    for f in findings:
        print(f"{f[0]}:{f[1]}: {f[2]}")
    print(f"secret scan: {scanned} files scanned, {len(findings)} finding(s)")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
