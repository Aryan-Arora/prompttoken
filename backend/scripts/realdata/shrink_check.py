"""Check diff trimming and function shortening on real code (docs/evidence.md, 6k). No model, no network.

    python scripts/realdata/shrink_check.py [git repository]

Diffs: each commit's own diff is sent through Auto, applied with `git apply` to the parent commit,
and must give exactly the files of the commit. Functions: for each sampled standard-library file the
prompt asks about one function chosen at random (seed 0); the output must parse, and that function
must come back byte for byte. This measures size and correctness of the edit, not answer quality.
"""
import ast
import random
import statistics
import subprocess
import sys
import sysconfig
import tempfile
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BACKEND))
from app import code_shrink, services  # noqa: E402

REPO = Path(sys.argv[1] if len(sys.argv) > 1 else BACKEND.parent).resolve()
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


if __name__ == "__main__":
    diffs()
    functions()
