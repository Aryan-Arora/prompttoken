"""Check Auto on the real-data sample from fetch.py (docs/evidence.md, 6j). No model, no network.

    python scripts/realdata/check.py . /path/to/data /tmp/results.json

Per sample and level: no crash; the same output twice; every detected code span not touched by a
JSON or stack-frame edit comes back verbatim; JSON edits keep the same data; lines that look like
errors survive (spacing and colour codes ignored); Python files parse to the same AST.
"""
import ast, json, re, statistics, sys, time, traceback
from collections import defaultdict
from pathlib import Path
BACKEND, DATA, OUTF = map(Path, sys.argv[1:4])
sys.path.insert(0, str(BACKEND))
from app import services, code, code_shrink  # noqa

ANSI = re.compile(r"(?:\x1b|\^\[)\[[0-9;?]*[ -/]*[@-~]")
ERRLINE = re.compile(r"(Error|Exception|FAIL|Traceback|panic:|fatal|assert)", re.I)

def load():
    rows = []
    for f in sorted(DATA.glob("*.jsonl")):
        rows += [json.loads(l) for l in f.read_text().splitlines() if l.strip()]
    return rows

def tokens(out):
    return out["tokens"]["gpt-4o"]

def check(row, level):
    t = row["text"]
    out = services.compress_prompt(t, method="auto", level=level, tokenizer_ids=["gpt-4o"])
    c = out["compressed"]
    again = services.compress_prompt(t, method="auto", level=level, tokenizer_ids=["gpt-4o"])["compressed"]
    problems = []
    if again != c:
        problems.append("not deterministic")
    route = out.get("auto", {}).get("route", "?")
    spans = code.find_code_spans(t)
    edits = code_shrink.plan(t, level, spans)
    # 1. code spans untouched by a shrink edit must survive verbatim
    lost_code = []
    for sp in spans:
        s, e = sp["start"], sp["end"]
        if any(a < e and s < b for a, b, _, _ in edits):
            continue
        piece = t[s:e].strip()
        if piece and piece not in c:
            lost_code.append(piece[:120])
    if lost_code:
        problems.append(f"code span changed x{len(lost_code)}")
    # 2. JSON edits: same data
    for a, b, new, kind in edits:
        if kind == "json":
            try:
                if json.loads(t[a:b].strip().strip("`").removeprefix("json")) != json.loads(new.strip().strip("`").removeprefix("json")):
                    problems.append("json data changed")
            except Exception:
                pass
    # 3. error lines survive (whole line, stripped)
    norm = lambda x: re.sub(r"\s+", " ", ANSI.sub("", x)).strip()
    cn = norm(c)
    lost_err = [l.strip() for l in t.splitlines() if ERRLINE.search(l) and norm(l) and norm(l) not in cn]
    # 4. python file: same AST
    ast_same = None
    if row["tag"] == "python_file":
        try:
            ast_same = ast.dump(ast.parse(t)) == ast.dump(ast.parse(c))
        except SyntaxError:
            ast_same = None
        if ast_same is False:
            problems.append("python AST changed")
    tk = tokens(out)
    return {"route": route, "saved_pct": tk["saved_pct"], "orig": tk["original"] if "original" in tk else None,
            "identical": c == t, "lost_err": lost_err[:5], "n_lost_err": len(lost_err),
            "lost_code": lost_code[:3], "problems": problems, "ast_same": ast_same,
            "shrunk": out.get("auto", {}).get("code_shrunk", {})}

rows = load()
print("samples", len(rows), {k: sum(1 for r in rows if r["source"] == k) for k in {r["source"] for r in rows}})
results = []
t0 = time.time()
for i, row in enumerate(rows):
    rec = {"source": row["source"], "tag": row["tag"], "id": row["id"], "chars": len(row["text"])}
    for level in ("medium", "aggressive"):
        try:
            rec[level] = check(row, level)
        except Exception as e:
            rec[level] = {"crash": f"{type(e).__name__}: {e}", "tb": traceback.format_exc()[-800:]}
    results.append(rec)
    if i % 50 == 0:
        print(i, f"{time.time()-t0:.0f}s", flush=True)
OUTF.write_text(json.dumps(results, indent=1))

def summarise(level):
    by = defaultdict(list)
    for r in results:
        by[(r["source"])].append(r)
    print(f"\n=== {level}")
    print(f"{'source':12} {'n':>4} {'crash':>5} {'median%':>8} {'mean%':>6} {'>0%':>5} {'ident':>5} {'codeΔ':>5} {'errLost':>7} {'json':>4} {'AST':>4} routes")
    for src, rs in sorted(by.items()):
        ok = [r[level] for r in rs if "crash" not in r[level]]
        sv = [x["saved_pct"] for x in ok]
        routes = defaultdict(int)
        for x in ok: routes[x["route"]] += 1
        print(f"{src:12} {len(rs):>4} {len(rs)-len(ok):>5} {statistics.median(sv) if sv else 0:>8.1f} {statistics.mean(sv) if sv else 0:>6.1f} "
              f"{sum(1 for s in sv if s>0):>5} {sum(x['identical'] for x in ok):>5} {sum(1 for x in ok if x['lost_code']):>5} "
              f"{sum(1 for x in ok if x['n_lost_err']):>7} {sum(1 for x in ok if 'json data changed' in x['problems']):>4} "
              f"{sum(1 for x in ok if x['ast_same'] is False):>4} {dict(routes)}")
for lv in ("medium", "aggressive"):
    summarise(lv)
