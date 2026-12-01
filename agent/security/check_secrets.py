#!/usr/bin/env python3
"""Stop secrets and personal data before they reach this public repo (asked by Mohammed, 01/12/2026).

Usage (inside the repo, on the marketmall-media branch):
    python3 agent/security/check_secrets.py         scan what would leave this computer: unpushed commits,
                                                    staged and unstaged changes, untracked files
    python3 agent/security/check_secrets.py --all   scan every tracked file of the branch

Prints "file:line: kind" (never the value) and exits 1 when something looks like an API key, a token,
a password, a private key, a .env-style file, an e-mail address or a Moroccan phone number.
"""
import pathlib
import re
import subprocess
import sys

REPO = pathlib.Path(__file__).resolve().parents[2]
PATTERNS = {
    "Google API key": r"AIza[0-9A-Za-z_\-]{35}",
    "OpenAI/Anthropic key": r"\bsk-(?:ant-|proj-)?[A-Za-z0-9_\-]{20,}",
    "GitHub token": r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{20,})",
    "AWS key": r"\bAKIA[0-9A-Z]{16}\b",
    "Slack token": r"\bxox[abprs]-[A-Za-z0-9-]{10,}",
    "Stripe key": r"\b[rs]k_live_[A-Za-z0-9]{16,}",
    "Google OAuth token": r"\bya29\.[0-9A-Za-z_\-]{20,}",
    "private key": r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
    "secret value": r"(?i)\b[A-Z0-9_]*(?:API_KEY|SECRET|TOKEN|PASSWORD|PASSWD)[A-Z0-9_]*[\"']?\s*[=:]\s*[\"']?"
                    r"(?!\$\{\{)[A-Za-z0-9_/+=\-]{20,}",
    "e-mail address": r"\b[A-Za-z0-9._%+\-]+@(?!users\.noreply\.github\.com\b)[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b",
    "phone number": r"(?<![\w.+\-])(?:\+212|00212|0)[\s\-]?[5-7](?:[\s\-]?\d\d){4}(?![\w.])",
}
RULES = [(kind, re.compile(rx)) for kind, rx in PATTERNS.items()]
BAD_NAME = re.compile(r"(^|/)(\.env(\..*)?|[^/]*\.(pem|key|p12|pfx|keystore)|id_(rsa|ed25519|ecdsa)[^/]*|"
                      r"credentials[^/]*\.json|service[-_]?account[^/]*\.json|secrets?/.*)$", re.I)
BINARY_EXT = {".mp4", ".mp3", ".wav", ".jpg", ".jpeg", ".png", ".webp", ".gif", ".woff2", ".woff", ".ttf"}


def git(*args):
    return subprocess.run(["git", *args], cwd=REPO, capture_output=True, text=True)


def text_of(path: pathlib.Path):
    if path.suffix.lower() in BINARY_EXT or not path.is_file():
        return None
    data = path.read_bytes()
    if b"\0" in data[:8192]:
        return None
    return data.decode("utf-8", errors="replace")


def scan_lines(name, lines, findings):
    for no, line in lines:
        for kind, rx in RULES:
            if rx.search(line):
                findings.append(f"{name}:{no}: {kind}")


def main():
    findings, names = [], set()
    if "--all" in sys.argv:
        for name in git("ls-files", "-z").stdout.split("\0"):
            if name:
                names.add(name)
                txt = text_of(REPO / name)
                if txt is not None:
                    scan_lines(name, enumerate(txt.splitlines(), 1), findings)
    else:
        base = "@{u}" if git("rev-parse", "--verify", "-q", "@{u}").returncode == 0 else "origin/marketmall-media"
        diff = git("diff", "--no-color", "-U0", "--no-ext-diff", base, "--").stdout
        current, no = None, 0
        for line in diff.splitlines():
            if line.startswith("+++ "):
                current = line[6:] if line.startswith("+++ b/") else None
                if current:
                    names.add(current)
            elif line.startswith("@@"):
                m = re.search(r"\+(\d+)", line)
                no = int(m.group(1)) if m else 0
            elif line.startswith("+") and current:
                scan_lines(current, [(no, line[1:])], findings)
                no += 1
        for name in git("ls-files", "--others", "--exclude-standard", "-z").stdout.split("\0"):
            if name:
                names.add(name)
                txt = text_of(REPO / name)
                if txt is not None:
                    scan_lines(name, enumerate(txt.splitlines(), 1), findings)
    findings += [f"{n}: secret-like file name" for n in sorted(names) if BAD_NAME.search(n)]
    if findings:
        print("BLOQUÉ : possible secret ou donnée personnelle (ne pas pousser) :")
        print("\n".join(sorted(set(findings))))
        return 1
    print(f"ok: {len(names)} fichier(s) vérifié(s), aucun secret trouvé")
    return 0


if __name__ == "__main__":
    sys.exit(main())
