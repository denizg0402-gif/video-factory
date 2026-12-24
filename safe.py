"""Güvenlik - nothing secret in a log, a file or a picture description.

GitHub masks the secrets of the repository in its own logs, but not in FILES a run writes (run.log of a rehearsal goes to a public
page). scrub() takes every secret value of the environment and everything that looks like a key or a token out of a text.

    python safe.py FILE ...      cleans the files in place
    python safe.py scan [DIR]    looks for keys in all files of the repository; exit code 1 when one is found (Self test)
"""
import os
import re
import sys

NAMES = re.compile(r"(KEY|TOKEN|SECRET|TOPIC|PASSWORD|ACCOUNT_ID|CLIENT_ID)$")
SHAPES = re.compile(r"AIza[0-9A-Za-z_\-]{35}|\bAQ\.[0-9A-Za-z_\-]{30,}|\b(?:gh[pousr])_[0-9A-Za-z]{30,}|github_pat_[0-9A-Za-z_]{40,}|\bsk-(?:or-v1-|proj-)?[0-9A-Za-z_\-]{24,}|\bgsk_[0-9A-Za-z]{30,}|"
                    r"GOCSPX-[0-9A-Za-z_\-]{20,}|\b1//0[0-9A-Za-z_\-]{30,}|\bya29\.[0-9A-Za-z_\-]{20,}|\bhf_[0-9A-Za-z]{30,}|\b\d{9,14}-[0-9a-z]{25,35}\.apps\.googleusercontent\.com|"
                    r"-----BEGIN [A-Z ]*PRIVATE KEY-----")
IN_URL = re.compile(r"([?&](?:key|token|access_token|api_key|refresh_token|client_secret|upload_id)=)[^&\s'\"]+|(Bearer\s+)[0-9A-Za-z_\-.]{16,}|(ntfy\.sh/)[0-9A-Za-z_\-]{6,}|(/accounts/)[0-9a-f]{32}")


def values():
    return sorted({v for k, v in os.environ.items() if NAMES.search(k) and len(v) >= 8 and not k.startswith(("GITHUB_", "ACTIONS_", "RUNNER_"))}, key=len, reverse=True)


def scrub(text):
    t = str(text)
    for v in values():
        t = t.replace(v, "***")
    t = IN_URL.sub(lambda m: next(g for g in m.groups() if g) + "***", t)
    return SHAPES.sub("***", t)


def scan(root="."):
    """[(file, what it looks like)] of everything that looks like a real key."""
    import subprocess
    files = subprocess.run(["git", "ls-files"], cwd=root, capture_output=True, text=True).stdout.split("\n")
    out = []
    for f in files:
        try:
            data = open(os.path.join(root, f), "rb").read()
        except OSError:
            continue
        if len(data) < 20_000_000:
            out += [(f, m.group(0)[:8] + "...") for m in SHAPES.finditer(data.decode("latin-1"))]
    return out


if __name__ == "__main__":
    if sys.argv[1:2] == ["scan"]:
        found = scan(sys.argv[2] if len(sys.argv) > 2 else ".")
        print("keys in the repository:", found or "none")
        sys.exit(1 if found else 0)
    for path in sys.argv[1:]:
        try:
            with open(path, encoding="utf-8", errors="replace") as fh:
                was = fh.read()
            now = scrub(was)
            if now != was:
                with open(path, "w", encoding="utf-8") as fh:
                    fh.write(now)
                print("cleaned", path)
        except OSError as e:
            print("not cleaned:", path, e)
            sys.exit(1)
