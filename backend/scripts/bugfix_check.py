"""Does a model still fix the bug when functions are shortened? (checklist C2, docs/evidence.md 6l)

    python scripts/bugfix_check.py build                       # makes the cases, no model
    python scripts/bugfix_check.py run --url http://127.0.0.1:8080/v1 --model NAME
    python scripts/bugfix_check.py report

Cases: one small bug is put into one function of one of Toksnip's own modules (the model cannot have
memorised them), at random. It counts only if Toksnip's own tests then fail. The prompt is what a
person would paste: the failing test's output and the file. Each prompt is sent twice, as written and
as Auto returns it at Aggressive. The function in the reply replaces the one in the buggy file and
the same tests run again: they pass or they do not. Nobody grades anything by eye.

A case is used only if Auto shortened at least one function, because otherwise there is nothing to
compare. That is decided before any model sees it.
"""
import argparse
import ast
import copy
import json
import math
import random
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

CASES = BACKEND / "data" / "bugfix_cases.json"  # git-ignored; `build` recreates it
RESULTS = BACKEND / "results"
SEED, WANTED, PER_MODULE, MAX_CHARACTERS = 0, 30, 5, 24_000
# module -> the tests that exercise it
MODULES = {
    "code": ["test_code_safety", "test_code_realdata"],
    "code_shrink": ["test_code_savings", "test_code_realdata"],
    "compressor": ["test_compressor", "test_diff", "test_launch_fixes"],
    "file_reader": ["test_mcp_files"],
    "improved": ["test_improved", "test_launch_fixes"],
    "language": ["test_language"],
    "limits": ["test_limits"],
    "lint": ["test_risk_lint"],
    "lm_pruner": ["test_lm_pruner"],
    "log_sources": ["test_log_sources"],
    "logs": ["test_logs"],
    "question_detect": ["test_question_detect"],
    "risk": ["test_risk_lint", "test_launch_fixes"],
    "router": ["test_router"],
    "weekly_email": ["test_weekly_email"],
}
ASK = ("This test fails. Find the bug in app/{module}.py and fix it. Reply with the complete corrected "
       "function in one Python code block, and nothing else in the block.")


# --- Bugs -------------------------------------------------------------------------------------------

SWAPS = {ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE, ast.GtE: ast.Gt, ast.Eq: ast.NotEq,
         ast.NotEq: ast.Eq, ast.In: ast.NotIn, ast.NotIn: ast.In, ast.Is: ast.IsNot, ast.IsNot: ast.Is,
         ast.And: ast.Or, ast.Or: ast.And, ast.Add: ast.Sub, ast.Sub: ast.Add}
CALLS = {"min": "max", "max": "min", "any": "all", "all": "any", "lstrip": "rstrip", "rstrip": "lstrip",
         "startswith": "endswith", "endswith": "startswith", "append": "extend"}


def sites(function):
    """Every (node, description) in a function where a one-token bug can be made."""
    out = []
    for n in ast.walk(function):
        if isinstance(n, ast.Compare) and type(n.ops[0]) in SWAPS:
            out.append((n, "comparison"))
        elif isinstance(n, ast.BoolOp):
            out.append((n, "and/or"))
        elif isinstance(n, (ast.BinOp, ast.AugAssign)) and type(n.op) in SWAPS:
            out.append((n, "plus/minus"))
        elif isinstance(n, ast.Constant) and type(n.value) is int:
            out.append((n, "off by one"))
        elif isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.Not):
            out.append((n, "missing not"))
        elif isinstance(n, ast.Call) and (getattr(n.func, "id", None) or getattr(n.func, "attr", None)) in CALLS:
            out.append((n, "wrong call"))
    return out


def broken(source, node, rng):
    """`source` with the bug made at `node`, changing only that expression's text."""
    new = copy.deepcopy(node)
    if isinstance(new, ast.Compare):
        new.ops[0] = SWAPS[type(new.ops[0])]()
    elif isinstance(new, (ast.BoolOp, ast.BinOp, ast.AugAssign)):
        new.op = SWAPS[type(new.op)]()
    elif isinstance(new, ast.Constant):
        new.value += rng.choice((-1, 1))
    elif isinstance(new, ast.UnaryOp):
        new = new.operand
    elif isinstance(new.func, ast.Name):
        new.func.id = CALLS[new.func.id]
    else:
        new.func.attr = CALLS[new.func.attr]
    raw, starts = source.encode(), [0]
    for line in raw.splitlines(keepends=True):
        starts.append(starts[-1] + len(line))
    a = starts[node.lineno - 1] + node.col_offset
    b = starts[node.end_lineno - 1] + node.end_col_offset
    text = ast.unparse(new)
    if isinstance(new, (ast.BoolOp, ast.Compare, ast.BinOp)):
        text = f"({text})" if not raw[a - 1:a] == b"(" or not raw[b:b + 1] == b")" else text
    return (raw[:a] + text.encode() + raw[b:]).decode()


# --- Running the tests ------------------------------------------------------------------------------

def workspace(folder):
    Path(folder).mkdir(exist_ok=True)
    for name in ("app", "tests", "scripts", "migrations"):
        shutil.copytree(BACKEND / name, Path(folder) / name, ignore=shutil.ignore_patterns("__pycache__"))
    for f in BACKEND.glob("*.*"):
        if f.is_file() and not f.name.startswith(".env"):
            shutil.copy(f, folder)
    return Path(folder)


def run_tests(space, module, source, only=None):
    """(passed, output) for the module's tests with `source` in place of the module."""
    target = space / "app" / f"{module}.py"
    original = target.read_text()
    target.write_text(source)
    try:
        names = [only] if only else [f"tests/{t}.py" for t in MODULES[module]]
        r = subprocess.run([sys.executable, "-B", "-m", "pytest", "-q", "-x", "--tb=short", "--no-header",
                            "-p", "no:cacheprovider", *names],
                           cwd=space, capture_output=True, text=True, timeout=120)
        return r.returncode, r.stdout
    except subprocess.TimeoutExpired:
        return -1, ""
    finally:
        target.write_text(original)


def attempt(job):
    """Make one bug and test it: (job, buggy source or None, pytest status, output)."""
    space, module, function, node, what, seed = job
    source = (BACKEND / "app" / f"{module}.py").read_text()
    bad = broken(source, node, random.Random(seed))
    try:
        ast.parse(bad)
    except SyntaxError:
        return job, None, 0, ""
    return (job, bad, *run_tests(space, module, bad))


def build(workers=4):
    from app import code_shrink, services
    rng, cases = random.Random(SEED), []
    tried = survived = unshortened = 0
    with tempfile.TemporaryDirectory() as folder:
        spaces = [workspace(Path(folder) / str(k)) for k in range(workers)]
        pool = []
        for module in MODULES:
            source = (BACKEND / "app" / f"{module}.py").read_text()
            status, out = run_tests(spaces[0], module, source) if len(source) <= MAX_CHARACTERS else (1, "too long")
            if status:
                print(f"skipping {module}: {out[-600:]}")
                continue
            for f, owner in code_shrink._functions(ast.parse(source)):
                pool += [(module, f"{owner}.{f.name}" if owner else f.name, node, what) for node, what in sites(f)]
        rng.shuffle(pool)
        seen, count = set(), {}
        while pool and len(cases) < WANTED:
            batch = []
            while pool and len(batch) < workers:  # one bug per function, a few functions per module
                module, function, node, what = pool.pop(0)
                if (module, function) not in seen and count.get(module, 0) < PER_MODULE:
                    batch.append((spaces[len(batch)], module, function, node, what, rng.random()))
            with ThreadPoolExecutor(workers) as threads:
                results = list(threads.map(attempt, batch))
            for (_, module, function, node, what, _), bad, status, out in results:
                if bad is None or (module, function) in seen or count.get(module, 0) == PER_MODULE or len(cases) == WANTED:
                    continue
                tried += 1
                if status != 1 or "= FAILURES =" not in out:  # not caught, or the module no longer imports
                    survived += 1
                    continue
                shown = out[out.index("\n", out.index("= FAILURES =")) + 1:].split("\n====")[0].strip("\n")
                prompt = f"{ASK.format(module=module)}\n\n{shown}\n\n```python\n{bad.rstrip()}\n```\n"
                small = services.compress_prompt(prompt, method="auto", level="aggressive", tokenizer_ids=["gpt-4o"])
                cut = small["auto"].get("code_shrunk", {}).get("functions", [])
                if not cut:
                    unshortened += 1
                    continue
                seen.add((module, function))
                count[module] = count.get(module, 0) + 1
                cases.append({"id": len(cases), "module": module, "function": function, "bug": what,
                              "line": node.lineno, "buggy": bad, "full": prompt, "short": small["compressed"],
                              "bug_was_cut": function.split(".")[-1] in cut, "cut": cut,
                              "tokens": small["tokens"]["gpt-4o"]})
                print(len(cases), module, function, what, "CUT" if cases[-1]["bug_was_cut"] else "",
                      small["tokens"]["gpt-4o"], f"(tried {tried}, uncaught {survived}, nothing to cut {unshortened})", flush=True)
    CASES.parent.mkdir(exist_ok=True)
    CASES.write_text(json.dumps(cases, indent=1))
    print(f"{len(cases)} cases from {tried} bugs tried; {survived} not caught by a test, {unshortened} left nothing to shorten")


# --- Model ------------------------------------------------------------------------------------------

def ask(url, model, prompt, key=None, limit=6000):
    body = {"model": model, "messages": [{"role": "user", "content": prompt}], "temperature": 0, "seed": 0,
            "max_tokens": limit}
    head = {"Content-Type": "application/json", **({"Authorization": f"Bearer {key}"} if key else {})}
    request = urllib.request.Request(url.rstrip("/") + "/chat/completions", json.dumps(body).encode(), head)
    with urllib.request.urlopen(request, timeout=3600) as r:
        reply = json.load(r)
    return reply["choices"][0]["message"].get("content") or "", reply["choices"][0]["finish_reason"], reply.get("usage", {})


def _definitions(tree):
    from app import code_shrink
    return {(owner, f.name): f for f, owner in code_shrink._functions(tree)}


def patched(buggy, reply):
    """The buggy file with each function in the reply put in place of its namesake, or None."""
    from app import code_shrink
    blocks = re.findall(r"```(?:python|py)?[ \t]*\n(.*?)```", reply, re.S) or [reply]
    lines, changed = buggy.split("\n"), []
    ours = _definitions(ast.parse(buggy))
    for block in blocks:
        block = textwrap.dedent(block)
        try:
            theirs = _definitions(ast.parse(block))
        except SyntaxError:
            continue
        for (owner, name), f in theirs.items():
            match = [k for k in ours if k == (owner, name)] or [k for k in ours if k[1] == name]
            if len(match) != 1 or code_shrink.OMITTED in ast.get_source_segment(block, f):
                continue
            old = ours[match[0]]
            first = min([f.lineno] + [d.lineno for d in f.decorator_list])
            body = textwrap.dedent("\n".join(block.split("\n")[first - 1:f.end_lineno]))
            top = min([old.lineno] + [d.lineno for d in old.decorator_list])
            changed.append((top - 1, old.end_lineno, textwrap.indent(body, " " * old.col_offset)))
    if not changed:
        return None
    for a, b, body in sorted(changed, key=lambda c: -c[0]):
        lines[a:b] = body.split("\n")
    return "\n".join(lines)


def verify(shard):
    """On another machine: every module still passes its tests as written, and fails them with its bug."""
    with tempfile.TemporaryDirectory() as folder:
        space = workspace(folder)
        for case in chosen(shard):
            good = run_tests(space, case["module"], (space / "app" / f"{case['module']}.py").read_text())[0] == 0
            bad = run_tests(space, case["module"], case["buggy"])[0] == 1
            print(case["id"], case["module"], case["function"], "ok" if good and bad else "WRONG", flush=True)
            if not (good and bad):
                raise SystemExit(1)


def chosen(shard):
    """The cases of one machine: shard "0/10" is every tenth case from the first."""
    part, of = map(int, shard.split("/"))
    return json.loads(CASES.read_text())[part::of]


def run(url, model, key, out, shard="0/1"):
    cases = chosen(shard)
    done = json.loads(out.read_text())["rows"] if out.exists() else []
    seen = {(r["id"], r["arm"]) for r in done}
    with tempfile.TemporaryDirectory() as folder:
        space = workspace(folder)
        for case in cases:
            for arm in ("full", "short"):
                if (case["id"], arm) in seen:
                    continue
                began = time.time()
                reply, finish, usage = ask(url, model, case[arm], key)
                fixed_source = patched(case["buggy"], reply)
                passed = fixed_source is not None and run_tests(space, case["module"], fixed_source)[0] == 0
                done.append({**{k: case[k] for k in ("id", "module", "function", "bug", "bug_was_cut", "tokens")},
                             "arm": arm, "fixed": passed, "usable_reply": fixed_source is not None, "finish": finish,
                             "usage": usage, "seconds": round(time.time() - began), "reply": reply})
                out.write_text(json.dumps({"model": model, "seed": SEED, "rows": done}, indent=1))
                print(case["id"], arm, case["module"], case["function"], "FIXED" if passed else "not fixed", finish,
                      done[-1]["seconds"], "s", flush=True)


# --- Report -----------------------------------------------------------------------------------------

def interval(k, n, z=1.96):
    """95% Wilson interval for k of n, in percent."""
    if not n:
        return 0.0, 100.0
    p, d = k / n, 1 + z * z / n
    mid, half = (p + z * z / (2 * n)) / d, z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return 100 * (mid - half), 100 * (mid + half)


def report(out):
    rows = json.loads(out.read_text())["rows"]
    pairs = {}
    for r in rows:
        pairs.setdefault(r["id"], {})[r["arm"]] = r
    pairs = [p for p in pairs.values() if len(p) == 2]
    for name, group in (("all", pairs), ("buggy function kept", [p for p in pairs if not p["full"]["bug_was_cut"]]),
                        ("buggy function cut", [p for p in pairs if p["full"]["bug_was_cut"]])):
        n = len(group)
        full, short = sum(p["full"]["fixed"] for p in group), sum(p["short"]["fixed"] for p in group)
        lost = sum(p["full"]["fixed"] and not p["short"]["fixed"] for p in group)
        won = sum(p["short"]["fixed"] and not p["full"]["fixed"] for p in group)
        print(f"{name}: n={n}; fixed with the full file {full}, shortened {short}; lost {lost}, gained {won}; "
              f"intervals {[tuple(round(x) for x in interval(k, n)) for k in (full, short)]}")
    before, after = (sum(p["full"]["tokens"][k] for p in pairs) for k in ("before", "after"))
    print(f"tokens {before} -> {after} ({100 * (1 - after / before):.1f}% saved)")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("step", choices=("build", "verify", "run", "report"))
    p.add_argument("--url")
    p.add_argument("--model", default="model")
    p.add_argument("--key")
    p.add_argument("--shard", default="0/1", help="run part of the cases, e.g. 0/10")
    a = p.parse_args()
    result = RESULTS / f"bugfix_{re.sub(r'[^A-Za-z0-9.-]+', '-', a.model)}_n{WANTED}_seed{SEED}.json"
    if a.step == "build":
        build()
    elif a.step == "verify":
        verify(a.shard)
    elif a.step == "run":
        run(a.url, a.model, a.key, result, a.shard)
    else:
        report(result)
