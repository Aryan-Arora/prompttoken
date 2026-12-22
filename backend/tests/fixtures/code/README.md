# Code test set (checklist C2)

Realistic pasted-code prompts, written for Toksnip (no third-party logs or source files). Used by
`tests/test_code_savings.py` and `scripts/code_bench.py` so code savings can be re-measured:

    cd backend && python scripts/code_bench.py

| File | What it is |
|---|---|
| `python_traceback.txt` | Question + a Django-style Python traceback through framework frames |
| `chained_traceback.txt` | Python traceback with "During handling ... another exception occurred" |
| `node_stack.txt` | Question + a Node.js error stack through node_modules and node:internal |
| `java_stack.txt` | Question + a Java stack through Spring and JDK frames, with "Caused by" |
| `api_response.txt` | Question + a pretty-printed JSON API response |
| `package_json.txt` | Question + a pretty-printed package.json in a ```json fence |
| `pytest_output.txt` | pytest -v run: many passes, two failures |
| `jest_output.txt` | Jest run: passing suites, one failing test |
| `go_test_output.txt` | go test -v run with one failure |
| `python_module.txt` | Question + a multi-function Python module (byte-identical: nothing names a function) |
| `diff.txt` | Question + a unified git diff (context is trimmed; every change stays) |
| `traceback_and_module.txt` | Question + a Python traceback + the module it came from (functions are shortened at aggressive) |
