"""Check diff trimming and function shortening on real code (docs/evidence.md, 6k). No model, no network.

    python scripts/realdata/shrink_check.py [git repository]

Diffs: each commit's own diff is sent through Auto, applied with `git apply` to the parent commit,
and must give exactly the files of the commit. Functions: for each sampled standard-library file the
prompt asks about one function chosen at random (seed 0); the output must parse, and that function
must come back byte for byte. JavaScript and
TypeScript: the same on the website's npm packages, with the TypeScript compiler as the judge of syntax. This measures size and correctness of the edit, not answer quality.
"""
import ast
import json
import random
import statistics
import subprocess
import sys
import sysconfig
import tempfile
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BACKEND))
from app import code_js, code_shrink, services  # noqa: E402

REPO = Path(sys.argv[1] if len(sys.argv) > 1 else BACKEND.parent).resolve()
FRONTEND = BACKEND.parent / "frontend"  # needs `npm ci` for the JavaScript and TypeScript samples
COMMITS, FILES, MAX_CHARACTERS = 80, 80, 60_000


def git(*args, cwd=REPO, data=None):
    return subprocess.run(["git", *args], cwd=cwd, input=data, capture_output=True, check=True).stdout


def auto(text, level):
    out = services.compress_prompt(text, method="auto", level=level, tokenizer_ids=["gpt-4o"])
    return out, out["tokens"]["gpt-4o"]


def report(name, ok, counts):
    saved = [c["saved_pct"] for c in counts]
    before, after = sum(c["before"] for c in counts), sum(c["after"] for c in counts)
    print(f"{name}: {ok}/{len(counts)} correct; tokens saved: median {statistics.median(saved):.1f}%, "
          f"range {min(saved):.1f} to {max(saved):.1f}%, all together {100 * (1 - after / before):.1f}%")


def diffs():
    good, counts = 0, []
    with tempfile.TemporaryDirectory() as folder:
        git("clone", "-q", "--shared", "--no-checkout", str(REPO), folder)
        for commit in git("rev-list", "--no-merges", "HEAD").decode().split():
            if len(counts) == COMMITS:
                break
            parent = subprocess.run(["git", "rev-parse", "-q", "--verify", commit + "^"], cwd=REPO, capture_output=True)
            if parent.returncode:
                continue
            raw = git("diff", "--no-color", "--no-ext-diff", commit + "^", commit)
            try:
                patch = raw.decode()
            except UnicodeDecodeError:
                continue
            if not patch or len(patch) > MAX_CHARACTERS or "\r" in patch or "Binary files" in patch:
                continue
            out, count = auto("Review this change.\n\n" + patch, "medium")
            if out["auto"]["route"] != "code":
                continue
            small = out["compressed"]
            small = small[small.index("diff --git"):].rstrip("\n") + "\n"
            git("read-tree", commit + "^", cwd=folder)
            applied = subprocess.run(["git", "apply", "--cached", "-"], cwd=folder, input=small.encode(), capture_output=True)
            same = not applied.returncode and git("write-tree", cwd=folder) == git("rev-parse", commit + "^{tree}")
            good += same
            counts.append(count)
            if not same:
                print("  failed:", commit[:10], applied.stderr.decode()[:200])
    report("diffs (medium)", good, counts)


def functions():
    rng, good, counts = random.Random(0), 0, []
    files = sorted(Path(sysconfig.get_paths()["stdlib"]).glob("*.py"))
    rng.shuffle(files)
    for path in files:
        if len(counts) == FILES:
            break
        source = path.read_text(encoding="utf-8", errors="replace")
        if len(source) > MAX_CHARACTERS or "```" in source:
            continue
        found = [f for f, _ in code_shrink._functions(ast.parse(source))]
        if len(found) < 5:
            continue
        target = rng.choice(found)
        body = ast.get_source_segment(source, target)
        out, count = auto(f"Why does {target.name} fail?\n\n```python\n{source}\n```\n", "aggressive")
        try:
            ast.parse(out["compressed"].split("```python\n", 1)[1].rsplit("\n```", 1)[0])
            ok = body in out["compressed"]
        except (IndexError, SyntaxError):
            ok = False
        good += ok
        counts.append(count)
        if not ok:
            print("  failed:", path.name, target.name, out["auto"]["route"])
    report("functions (aggressive)", good, counts)


PARSE = """
const ts = require("typescript"), bad = [];
for (const [k, { path, text }] of JSON.parse(require("fs").readFileSync(0, "utf8")).entries()) {
  const out = ts.transpileModule(text, { fileName: path, reportDiagnostics: true,
    compilerOptions: { allowJs: true, jsx: 1, target: 99, module: 99 } });
  if (out.diagnostics.some(d => d.category === 1)) bad.push(k);
}
console.log(JSON.stringify(bad));
"""


def typescript_errors(files):
    """Indexes of files the TypeScript compiler, not our own parser, finds syntax errors in."""
    done = subprocess.run(["node", "-e", PARSE], cwd=FRONTEND, input=json.dumps(files), text=True,
                          capture_output=True, check=True)
    return set(json.loads(done.stdout))


def javascript(name, endings, fence, fenced=True):
    """The same check on the sources of the website's npm packages, at most 5 files from each."""
    rng, packages, rows = random.Random(0), {}, []
    root = FRONTEND / "node_modules"
    files = sorted(p for e in endings for p in root.rglob("*" + e) if ".d." not in p.name and ".min." not in p.name)
    rng.shuffle(files)
    for path in files:
        if len(rows) == FILES:
            break
        parts = path.relative_to(root).parts
        package = "/".join(parts[:2]) if parts[0].startswith("@") else parts[0]
        if packages.get(package, 0) == 5 or path.stat().st_size > MAX_CHARACTERS:
            continue
        source = path.read_text(encoding="utf-8", errors="replace").rstrip()
        # minified files have a few very long lines; nobody pastes those to ask about a function
        if "```" in source or max(map(len, source.split("\n"))) > 400:
            continue
        found = code_js.functions(source)
        if len(found) < 5:
            continue
        packages[package] = packages.get(package, 0) + 1
        target = rng.choice(found)
        prompt = f"Why does {target.name} fail?\n\n" + (f"```{fence}\n{source}\n```\n" if fenced else source + "\n")
        out, count = auto(prompt, "aggressive")
        small = out["compressed"]
        small = small.split(f"```{fence}\n", 1)[-1].rsplit("\n```", 1)[0] if fenced else small.split("\n\n", 1)[-1]
        rows.append({"path": path.name, "text": small, "source": source, "count": count, "name": target.name,
                     "kept": source[target.start:target.end] in small, "route": out["auto"]["route"]})
    before = typescript_errors([{"path": r["path"], "text": r["source"]} for r in rows])
    after = typescript_errors([{"path": r["path"], "text": r["text"]} for r in rows])
    ok = [r["kept"] and k not in after - before for k, r in enumerate(rows)]
    for k, r in enumerate(rows):
        if not ok[k]:
            print("  failed:", r["path"], r["name"], r["route"], "kept" if r["kept"] else "changed")
    report(f"{name} ({len(packages)} packages, aggressive{'' if fenced else ', no fence'})", sum(ok), [r["count"] for r in rows])


if __name__ == "__main__":
    diffs()
    functions()
    for fenced in (True, False):
        javascript("JavaScript", (".js", ".jsx", ".mjs", ".cjs"), "js", fenced)
        javascript("TypeScript", (".ts", ".tsx", ".mts"), "ts", fenced)
