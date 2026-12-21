# Round BY Report — GeoTruth

Baseline HEAD: `2c79a66` (Add Round BX report). Working dir:
`~/workspace/jlceda-ai-competition/geotruth`.

## 1. Baseline

Target: `tests/test_report_html.py::test_findings_table_exposes_attribution_candidates_evidence_and_action`.
The test looped `for idx in range(len(result["findings"]))` and compared
`text.count('<td class="attrib">')` / `<ul class="attrib">` to
`len(result["findings"])` with no exact-count pin, so empty findings would
pass vacuously.

Baseline pytest (`TMPDIR=/dev/shm/geotruth-tmp`):
`19 passed in 51.89s`.

## 2. Probe (determinism)

Ran `build_report(SIXLAYER)` in two separate Python processes
(`/home/hatch/workspace/.venvs/srs-server/bin/python`, TMPDIR=/dev/shm/geotruth-tmp)
and printed `len(result["findings"])`:

- run 1: `64`
- run 2: `64`
- `diff` of outputs: identical (no differences).

Count is deterministic at 64, so pinning is justified.

## 3. Changes

File touched: `tests/test_report_html.py` only. Added before the two
`text.count(...) == len(result["findings"])` assertions and the per-row loop:

```python
assert len(result["findings"]) == 64, (
    f"expected 64 findings, got {len(result['findings'])}"
)
```

Failure message reports the actual count. No other test or source file changed.

## 4. Verification

Re-ran `pytest tests/test_report_html.py -q` after the edit:
`19 passed in 52.32s` — test count unchanged (19), all pass.

## 5. Commits

- Code commit (author `caiminqian <caiminqian@gmail.com>`):
  `a5fcab8 test(report): pin findings count exactly`
  (staged only `tests/test_report_html.py`; unrelated untracked files left alone).
- Report commit: this file only, message `Add Round BY report`.
- No push.

## 6. New audit

`tests/test_attribute.py:140` (`test_all_cause_evidence_ids_are_from_the_same_finding`)
loops `for node in tree.candidate_leaves():` with three asserts (non-empty
evidence_ids, expected evidence mapping, exact evidence id set) but no pin on
the candidate count. If `candidate_leaves()` were empty, the loop would pass
vacuously and the `ids == {...}` assertion inside it would never run.

Probe (two separate Python processes, same `_finding(...)` args as the test):
both runs returned count `1`, cause id `["foreign_net_contact"]`; outputs
identical. Deterministic, so it is safe to pin in Round BZ.

AST scan of all `tests/test_*.py` for vacuous patterns:
- Loops with asserts whose iterable has no count pin: only the above site.
- `all()`/`any()` genexps: `test_sixlayer_v2.py:141-146` and `:79-81`
  are guarded by `len(findings) == 64` / non-empty asserts;
  `test_kicad.py` ones are preceded by exact count pins or non-empty asserts;
  `test_check4.py:450` is guarded by `len(missing) == 1` and `len(extras) == 1`;
  `test_disposition.py:322-325` has `assert relevant` before `all()`;
  `test_report_html.py:309` is guarded by `len(demo["line_widths"]) == 7`.
- Subset/`<=` sites found are not test assertion gates (set membership inside
  data checks, or numeric tolerance checks).
- `if`-only assert sites in `test_check1.py`, `test_inject.py`,
  `test_sixlayer_v2.py` are guarded by surrounding exact expectations/hit
  counters and fail elsewhere if the branch never triggers.

## 7. Proposal

Round BZ: in `tests/test_attribute.py::test_all_cause_evidence_ids_are_from_the_same_finding`,
add an exact pin before the loop, e.g.
`assert [node.cause_id for node in tree.candidate_leaves()] == ["foreign_net_contact"]`
(or `len(...) == 1` with actual in the message), matching the deterministic
probe. After that, the vacuous-loop sweep of existing test files is exhausted;
next axis should move to assertion-strength review (e.g. exact-count pins for
filtered non-empty lists in `test_kicad.py` / `test_check3.py`, or mutation
testing of report/attribute renderers).
