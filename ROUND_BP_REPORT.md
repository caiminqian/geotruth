# Round BP Report

## Baseline

- HEAD at start: `911b1c8` (Add Round BO report).
- Command: `TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check3.py -q`
- Result: 17 passed in 0.40s (matches coordinator baseline 17 passed).

## Probe evidence (prior, done twice)

- `nets == {'GND', '$1N1', 'VCC'}` in both runs.
- `sorted(nets) == ['$1N1', 'GND', 'VCC']` in both runs.
- Conclusion: exact set equality is safe for the clean fixture; no extra nets present.

## Changes

- File: `tests/test_check3.py` only (line 87, `test_clean_fixture_models_expected_elements`).
- Before: `assert {"VCC", "GND", "$1N1"}.issubset(nets), nets`
- After: `assert nets == {"VCC", "GND", "$1N1"}, nets`
- Rationale: subset check would pass if the loader started emitting extra/bogus nets (e.g. `None`, `""`, or a leaked net) on the clean fixture. Exact equality pins the full net set observed in the two probes.
- No other source or test files touched; untracked files left unstaged.

## Verification

- Same command after edit: 17 passed in 0.27s (count unchanged, all pass; also re-run after restart: 17 passed in 0.25s).

## Commits

- Code: `9e904db` — `test(check3): tighten nets subset assertion to exact equality` (author caiminqian <caiminqian@gmail.com>), only `tests/test_check3.py`.
- Report: this file, committed separately as `Add Round BP report`.
- No push performed.

## Next (Round BQ)

- Grep of `tests/` for loose collection assertions found one remaining subset check:
  `tests/test_check2.py:490`: `assert {"Power-5V", "Ground-GND"} <= {row["model"] for row in parts if row.get("lcsc_number") is None}`
  (comment at L488 explicitly says later expansion is allowed; tightening to equality needs probe/decision on whether the set is stable).
- Other matches are parsing guards (`len(...) >= 4`), threshold assertions (`margin >= ... - 1e-9`), or intentional membership/enum checks (`detail["disposition"] in (...)`, `(a, b) in EXPECTED_NET_PAIRS`), not loose collection assertions.
- If L490 is deemed intentionally open, the subset pattern is exhausted; propose new audit axis: exact `net` / `None`-leak checks on loader outputs across fixtures.
# Round BP Report

## Baseline
- Task baseline commit: `911b1c8` (Add Round BO report). Working tree had only unrelated untracked logs/fixtures.
- Baseline command: `TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check3.py -q`
- Baseline result: **17 passed**, rc=0.
- Note: the server restarted mid-round; the code commit below was already present at resume and was verified against the working tree and diff.

## Probe evidence
- `nets = {e.net for e in elements}` is a set built from `load_elements(FIXTURE)`.
- Ran a probe twice in separate python processes:
  - run 1: `{'GND', '$1N1', 'VCC'}`, sorted `['$1N1', 'GND', 'VCC']`
  - run 2: `{'$1N1', 'VCC', 'GND'}`, sorted `['$1N1', 'GND', 'VCC']`
- The elements as a set are identical across runs (only repr order varies due to hash randomization); sorted output diff is empty. Set equality is therefore deterministic.
