# Round BH Report — Exact observed values for remaining loose numeric bounds

## Baseline
- Commit: `471d084` ("Add Round BG report")
- Scope: only three assertions in three test files (remaining loose numeric bounds after Round BG grep audit).
- No changes to `src/` or other tests; unrelated untracked files untouched.

## Probe evidence
Probe script `/dev/shm/geotruth-tmp/probe_bh.py` run in two fresh processes (`probe1.txt`, `probe2.txt`);
`diff` was empty (IDENTICAL), confirming determinism.

| Location | Assertion before | Observed exact value | Verdict |
|---|---|---|---|
| `tests/test_pad_hole_geometry.py:110` | `0.0 < clearance < 1.0` | `0.084` (SPACING_VIOLATION) | Tightened to `== 0.084` |
| `tests/test_pad_hole_geometry.py:124` | `clearance < 0.0` | `-1.913` (FOREIGN_NET_SHORT) | Tightened to `== -1.913` |
| `tests/test_report_html.py:300` | `max(xs) > 3500` | `max(xs) = 3543.309` (`min(xs) = 0.0`, n=4) | Tightened to `== 3543.309`; `min(xs) == 0.0` kept |
| `tests/test_sixlayer_v2.py:236` | `containment_margin < 12.0` | `11.417` | Tightened to `== 11.417` |
| `tests/test_sixlayer_v2.py:247` | `distance > 6.0` | Both ordered pairs `('5V','3V3')` and `('3V3','5V')`: `78.74019999999973`; min `78.74019999999973` | Tightened in-loop to `== 78.74019999999973`; pair invariant and message preserved |

Left as-is: none in scope — all five were deterministic, so all were tightened.

## Changes
- `tests/test_pad_hole_geometry.py`: lines 110, 124 tightened to exact observed clearance values (failure messages kept).
- `tests/test_report_html.py`: line 300 tightened `max(xs)` to exact observed 3543.309 (kept `min(xs) == 0.0`).
- `tests/test_sixlayer_v2.py`: line 236 tightened `containment_margin` to 11.417; line 247 loop invariant kept with exact observed pair distance 78.74019999999973.

## Verification
Sequential pytest runs with `TMPDIR=/dev/shm/geotruth-tmp` and `/home/hatch/workspace/.venvs/srs-server/bin/python -m pytest <file> -q`:

Before edits (baseline):
- `tests/test_pad_hole_geometry.py`: 9 passed, rc=0
- `tests/test_report_html.py`: 19 passed, rc=0 (76.84s)
- `tests/test_sixlayer_v2.py`: 8 passed, rc=0 (46.09s)

After edits:
- `tests/test_pad_hole_geometry.py`: 9 passed, rc=0
- `tests/test_report_html.py`: 19 passed, rc=0 (78.17s)
- `tests/test_sixlayer_v2.py`: 8 passed, rc=0 (49.75s)

Counts unchanged, all rc=0.

## Commits
- `8bed44a` — `Tighten pad-hole, board outline, sixlayer assertions to exact observed values` (author `caiminqian <caiminqian@gmail.com>`), only the three test files staged.
- Report commit: this file (`ROUND_BH_REPORT.md`), committed separately.

## Propose next
- Run a full grep audit for any remaining inequality bounds (e.g. `>`, `<`, `>=`, `<=` with numeric literals) outside semantic set-inclusion checks; verify determinism before tightening each.
- Optionally run the full test suite sequentially with `TMPDIR=/dev/shm/geotruth-tmp` to confirm no cross-file regressions.
- No push (per instructions).
