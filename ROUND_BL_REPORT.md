# Round BL Report — tighten check1 kinds membership assertions

Baseline: `c443a64` (Add Round BK report). Code commit `208ef08`
(`test(check1): tighten kinds membership assertions to exact ordered lists`).

## 1. Verification (post-code commit, no edits this round)

```
git log -2
208ef08 test(check1): tighten kinds membership assertions to exact ordered lists
c443a64 Add Round BK report

git show --stat HEAD
 tests/test_check1.py | 8 ++++----
 1 file changed, 4 insertions(+), 4 deletions(-)

TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check1.py -q
10 passed in 0.56s  (exit code 0)

grep -n 'in kinds' tests/test_check1.py
(no output, exit code 1)
```

Result: `10 passed`, exit code `0`; loose `in kinds` grep empty.

## 2. Scope (4 sites, `tests/test_check1.py` only)

- L71 (`test_missing_vcc_stub_flag_unattached`): `assert "NET_FLAG_UNATTACHED" in kinds`
- L79 (same test): `assert "PIN_UNCONNECTED" in kinds`
- L155 (`test_shifted_wire_start_near_miss`): `assert "WIRE_ENDPOINT_NEAR_MISS" in kinds`
- L164 (same test): `assert "PIN_UNCONNECTED" in kinds`

All four were loose membership checks that would pass on extra findings.
Tightened to exact ordered-list equality (commit `208ef08`):

- L71 and L79: `assert kinds == ["NET_FLAG_UNATTACHED", "PIN_UNCONNECTED"]`
- L155 and L164: `assert kinds == ["PIN_UNCONNECTED", "WIRE_ENDPOINT_NEAR_MISS"]`

No other lines changed; no invariant weakened; no src/ or other tests touched.

## 3. Values observed

Exact kinds lists asserted by the tightened sites:

- L71 / L79: `["NET_FLAG_UNATTACHED", "PIN_UNCONNECTED"]`
- L155 / L164: `["PIN_UNCONNECTED", "WIRE_ENDPOINT_NEAR_MISS"]`

## 4. Commits

- `208ef08` — `test(check1): tighten kinds membership assertions to exact ordered lists`
  (`tests/test_check1.py` only, author `caiminqian <caiminqian@gmail.com>`).
- Report commit — `Add Round BL report` (`ROUND_BL_REPORT.md` only, same author).

Note: the original Round BL run died after the code commit (`208ef08`) and
before the report was written. This report is the tail-only rerun; no code or
test files were modified.

## 5. Propose Next

Next round target: `tests/test_check2.py` (same loose-membership class).

- L253 (`test_swapping_d1_pin_numbers_is_found`):
  `assert "PIN_FUNCTION_MISMATCH" in kinds or "POLARITY_NET_SUSPECT" in kinds, kinds`
  — a disjunction, so either kind alone passes. Observed kinds:
  `['PIN_FUNCTION_MISMATCH', 'PIN_FUNCTION_MISMATCH', 'POLARITY_NET_SUSPECT']`.
- L261 (`test_mutated_pad_number_breaks_number_set`):
  `assert "PIN_PAD_NUMBER_MISMATCH" in kinds, kinds` — loose membership.
  Observed kinds: `['PIN_PAD_NUMBER_MISMATCH']`.

Lower-priority truthiness candidates found in the same scan (do not edit yet):
`tests/test_check4.py:105` (`assert changed`) and `tests/test_kicad.py:216`
(`assert findings`).
