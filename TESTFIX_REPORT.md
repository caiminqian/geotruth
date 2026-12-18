# Test Fix Report

## Symptom

`tests/test_disposition.py`, `tests/test_inject.py`, and `tests/test_report_html.py`
failed in a clean environment whenever `/tmp/opencode` was absent. Their
`_workspace()` / `_tempdir()` helpers hardcoded `dir="/tmp/opencode"` in
`tempfile.mkdtemp(...)`. If that directory did not exist, `mkdtemp` raised
`FileNotFoundError` before the first fixture was written.

## Root Cause

The tests assumed an environment-local scratch directory created by an
external tool (the approved `/tmp/opencode` sandbox workspace). That directory
is not part of the repository and is not guaranteed to exist in a fresh
shell, CI container, or another user's environment. The failure was purely a
test-fixture setup dependency; production code paths were never reached.

## Fix

Removed the hardcoded `dir="/tmp/opencode"` argument from all three test
helpers so that `tempfile.mkdtemp` uses the process default temporary directory.
The helper prefixes (`geotruth-disposition-`, `geotruth-inject-`,
`geotruth-html-`) and existing cleanup behavior are unchanged.

Pairs of files:

- `tests/test_disposition.py`
- `tests/test_inject.py`
- `tests/test_report_html.py`

No `src/` behavior was changed.

## Verification

Run in a fresh shell with the repository root as CWD:

```sh
for t in tests/test_*.py; do PYTHONPATH=src python3 "$t"; done
```

Result: 19 test scripts, all exit 0. This includes the three previously
failing suites:

- `test_disposition.py`: `11 disposition tests passed`
- `test_inject.py`: 11 PASS, rc 0
- `test_report_html.py`: 19 PASS, rc 0

Additionally verified the failure mode by temporarily moving `/tmp/opencode`
aside: all three suites failed with `FileNotFoundError` before the fix, and
all three passed afterward without the directory restored.
