# Round BS Report

Baseline HEAD: `cfa9af3` (Add Round BR report). Working tree had unrelated
untracked files only; none were staged or touched.

## Target and fixtures

`tests/test_sixlayer_v2.py` lines 183 and 206 asserted:
`assert "e1" in (finding.detail["primitive_id_a"], finding.detail["primitive_id_b"])`
in `test_sixlayer_pour_cut_through_pad_center_is_hard` and
`test_sixlayer_pour_intrudes_past_pad_edge_is_hard`. The helpers
`_read_lines`, `_set_pour_left_edge` and `_write_tmp` move the `e36` POUR left
edge to `2527.1668` and `2500.0` respectively; `check_spacing` returns 64
findings with exactly one HARD finding in each test.

## Determinism probe

Reproduced each fixture in two separate Python processes
(`/tmp/opencode/probe_bs.py` -> `/tmp/opencode/bs_run1.json`, `bs_run2.json`),
printing `primitive_id_a`, `primitive_id_b`, nets and kinds for the selected
HARD finding(s). `diff -u bs_run1.json bs_run2.json` was empty: outputs were
byte-identical.

- cut_through: a=`e36`, b=`e1`; nets a=`3V3`, b=`5V`; kinds POUR/PAD;
  64 findings, 1 HARD.
- intrudes: a=`e36`, b=`e1`; nets a=`3V3`, b=`5V`; kinds POUR/PAD;
  64 findings, 1 HARD.

Deterministic, so tightening proceeded.

## Baseline test count

Command (after `mkdir -p /dev/shm/geotruth-tmp`):
`TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_sixlayer_v2.py -q`

Baseline result: **8 passed** in 28.52s.

## Changes

Only `tests/test_sixlayer_v2.py` was edited (both tests, lines 183/184 and
206/207): replaced each in-tuple membership check with exact equality pins:

- `assert finding.detail["primitive_id_a"] == "e36", finding.detail["primitive_id_a"]`
- `assert finding.detail["primitive_id_b"] == "e1", finding.detail["primitive_id_b"]`

Failure messages include the actual field values.

## Verification

Same pytest command after edit: **8 passed** in 28.59s (count unchanged, all
pass).

## Commits

- `9b86868` — `test(sixlayer): pin primitive_id sides exactly`
  (author caiminqian <caiminqian@gmail.com>; only `tests/test_sixlayer_v2.py`;
  no push)
- Report committed separately: `Add Round BS report`.

## Remaining loose assertions / next site

Grep of `tests/` for `issubset`, `<= set`, membership-only asserts, membership
in tuples/lists, `len(...) >=`, and filter-selected assertions:

- The in-tuple membership pattern is exhausted: `grep -rnE "assert .+ (in|not in) \(" tests/`
  returns no hits.
- Only remaining subset assertion: `tests/test_attribute.py:146`
  `assert set(node.evidence_ids) <= ids, node.cause_id` (preceded by exact
  equality at :142-145, so lower risk).
- Next concrete site for Round BT: `tests/test_inject.py:207`
  `assert case.target["line_id"] in removed_ids` (membership-only; the
  `len(lines) == len(original) - 1` guard does not pin that exactly the target
  ID was removed). Probe whether `removed_ids` is always
  `[case.target["line_id"]]`, then pin exact value/list.
- Filter-selected checks reviewed: `test_disposition.py:317-325` already guards
  with `assert relevant, case.case_id` before `all(...)`, so not vacuous.
