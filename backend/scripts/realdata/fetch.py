"""Fetch a random sample of real code prompts for the real-data trial (docs/evidence.md, 6j).

    python -I scripts/realdata/fetch.py /some/empty/dir

Sources: WildChat-1M (real ChatGPT prompts, ODC-BY; first user turn only), codeparrot-clean-valid
(Python files), merged public GitHub PR diffs and failed GitHub Actions logs (needs `gh` signed in).
The data is third-party and may hold personal details: keep it local, never commit it. Treat it as
untrusted (run Python on it with -I, keep it in its own directory).
"""
import json, random, subprocess, sys, time, urllib.parse, urllib.request, hashlib
from pathlib import Path
OUT = Path(sys.argv[1]); OUT.mkdir(exist_ok=True)
rng = random.Random(20261219)
HF = "https://datasets-server.huggingface.co"

def get(url, tries=4):
    for i in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=40) as r:
                return json.load(r)
        except Exception as e:
            print("  retry", i, e, file=sys.stderr); time.sleep(3 * (i + 1))
    return None

def wildchat():
    queries = {
        "py_trace": "Traceback", "js_error": "TypeError", "java": "Exception in thread",
        "json": "json", "pytest": "pytest", "npm": "npm ERR", "jest": "jest", "go": "golang",
        "error_code": "error", "code": "code", "fix": "fix this code", "diff": "diff --git",
    }
    seen, rows = set(), []
    for tag, q in queries.items():
        base = f"{HF}/search?dataset=allenai/WildChat-1M&config=default&split=train&query={urllib.parse.quote(q)}"
        first = get(base + "&offset=0&length=1")
        if not first: continue
        total = min(first.get("num_rows_total", 0), 100000)
        got = 0
        for _ in range(2):
            off = rng.randrange(0, max(1, total - 25))
            page = get(base + f"&offset={off}&length=20")
            if not page: continue
            for r in page["rows"]:
                conv = r["row"]["conversation"]
                user = next((t["content"] for t in conv if t["role"] == "user"), "")
                if not (200 <= len(user) <= 60000): continue
                h = hashlib.sha1(user.encode()).hexdigest()
                if h in seen: continue
                seen.add(h); got += 1
                rows.append({"source": "wildchat", "tag": tag, "id": r["row"]["conversation_hash"], "text": user})
            time.sleep(1)
        print("wildchat", tag, "total", total, "kept", got)
    return rows

def codeparrot(n=120):
    rows = []
    base = f"{HF}/rows?dataset=codeparrot/codeparrot-clean-valid&config=default&split=train"
    info = get(base + "&offset=0&length=1"); total = info["num_rows_total"]
    for _ in range(n // 10):
        off = rng.randrange(0, total - 10)
        page = get(base + f"&offset={off}&length=10")
        for r in (page or {}).get("rows", []):
            c = r["row"]["content"]
            if 200 <= len(c) <= 60000:
                rows.append({"source": "codeparrot", "tag": "python_file", "id": f"{r['row']['repo_name']}/{r['row']['path']}", "text": c})
        time.sleep(1)
    print("codeparrot kept", len(rows))
    return rows

def gh(*args):
    p = subprocess.run(["gh", *args], capture_output=True, text=True, timeout=120)
    return p.stdout if p.returncode == 0 else ""

def gh_diffs(n=40):
    rows = []
    for lang in ["python", "typescript", "go", "java", "rust", "javascript"]:
        page = rng.randrange(1, 10)
        res = gh("api", f"search/issues?q=is:pr+is:merged+language:{lang}+is:public&per_page=20&page={page}")
        items = json.loads(res)["items"] if res else []
        rng.shuffle(items)
        for it in items[:7]:
            repo = it["repository_url"].split("/repos/")[1]
            d = gh("pr", "diff", str(it["number"]), "-R", repo)
            if 100 <= len(d) <= 60000:
                rows.append({"source": "github_pr", "tag": f"diff_{lang}", "id": f"{repo}#{it['number']}", "text": d})
    print("diffs kept", len(rows))
    return rows

def gh_ci_logs():
    rows = []
    repos = ["pytest-dev/pytest", "psf/requests", "pallets/flask", "fastapi/fastapi", "jestjs/jest",
             "vitest-dev/vitest", "golang/go", "spf13/cobra", "rust-lang/cargo", "spring-projects/spring-boot",
             "django/django", "pydantic/pydantic", "vercel/next.js", "facebook/react", "tokio-rs/tokio"]
    for repo in repos:
        res = gh("run", "list", "-R", repo, "--status", "failure", "--limit", "15", "--json", "databaseId")
        ids = [r["databaseId"] for r in json.loads(res)] if res else []
        rng.shuffle(ids)
        for rid in ids[:2]:
            log = gh("run", "view", str(rid), "-R", repo, "--log-failed")
            if len(log) < 200: continue
            # gh prefixes "job\tstep\ttimestamp " -> strip to what a user would paste
            lines = [l.split("\t", 2)[-1] for l in log.splitlines()]
            lines = [l[29:] if len(l) > 28 and l[4] == "-" and l[10] == "T" else l for l in lines]
            text = "\n".join(lines[-400:])
            rows.append({"source": "github_ci", "tag": "ci_log", "id": f"{repo}/{rid}", "text": text})
    print("ci logs kept", len(rows))
    return rows

for name, fn in [("codeparrot", codeparrot), ("diffs", gh_diffs), ("ci", gh_ci_logs), ("wildchat", wildchat)]:
    f = OUT / f"{name}.jsonl"
    if f.exists(): print("skip", name); continue
    rows = fn()
    f.write_text("".join(json.dumps(r) + "\n" for r in rows))
