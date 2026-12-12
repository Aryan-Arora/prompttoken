"""The vocabularies bundled into the PyPI package and Docker image are used with no network."""
import os
import subprocess
import sys
from pathlib import Path

from app import prefetch


def test_bundled_files_are_used_offline(tmp_path):
    vocab = tmp_path / "vocab"
    prefetch.bundle(["gpt-4o", "llama"], dest=vocab)
    assert list((vocab / "tiktoken").iterdir()) and (vocab / "hf" / "TinyLlama--TinyLlama-1.1B-Chat-v1.0").is_dir()
    env = {k: v for k, v in os.environ.items() if k not in ("TIKTOKEN_CACHE_DIR", "HF_HOME")}
    env.update(TOKSNIP_VOCAB_DIR=str(vocab), HOME=str(tmp_path), HF_HOME=str(tmp_path / "empty-hf"),
               HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
    code = ("import os; from app import tokenizers as t; "
            "assert os.environ['TIKTOKEN_CACHE_DIR'].endswith('tiktoken'); "
            "print(t.tokenize('Hello Toksnip', 'gpt-4o')['count'], t.tokenize('Hello Toksnip', 'llama')['count'])")
    out = subprocess.run([sys.executable, "-c", code], cwd=Path(__file__).resolve().parent.parent,
                         env=env, capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stderr[-2000:]
    a, b = map(int, out.stdout.split()[-2:])
    assert a > 0 and b > 0
