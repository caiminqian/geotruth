# Round DG Report

## Baseline

Starting HEAD observed at task start: `a4dfb24` (docs: add Round DF report).
(Before the code commit, HEAD had moved to `b3f8088`, the same DF report
re-committed after a reset to `db3539b`; the DG code commit therefore has
parent `b3f8088`.)

```
TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check3.py -q
17 passed in 0.25s
```

Scope: only `tests/test_check3.py`; no production change.

## Probe

The first three detail-only tests in `tests/test_check3.py` (existing
`hit.detail`/`f.detail`/`serialized["detail"]` equality without full-finding
equality) are:

1. `test_larger_threshold_reports_real_spacing_violation`
2. `test_thick_foreign_line_is_copper_contact_not_wider_spacing`
3. `test_spacing_clearance_is_reduced_by_half_widths`

Probed each in two separate processes via `/dev/shm/geotruth-tmp/probe_dg.py`,
dumping `[f.to_dict() for f in findings]` plus count/kind order and the test 3
"farther" no-finding case as sorted JSON (`sort_keys=True,
ensure_ascii=False`). Both outputs were byte-identical (`cmp` exit 0; both
sha256 `61c9f0d2f4b9f0b2fe8898094a06f9938cea0e8b3171a1e194426b4d3bf92d1a`,
2,587 bytes).

- `test_larger_threshold_reports_real_spacing_violation`: count **1**, order
  `["SPACING_VIOLATION"]`; full serialized finding has top-level
  `kind/message/net/x/y/detail/level` (`level` `"HARD"` is present because
  findings are `PourFinding` and `to_dict()` is `asdict`), with inline detail
  plus disposition fields (`clearance=9.569`, `threshold=10.0`, via/pad pair).
- `test_thick_foreign_line_is_copper_contact_not_wider_spacing`: count **1**,
  order `["FOREIGN_NET_SHORT"]`; full serialized finding has
  `level="HARD"`, `net="A"`, `x=5.0`, `y=0.0`, `clearance=-1.0`, and no
  disposition fields (`attach_dispositions=False`).
- `test_spacing_clearance_is_reduced_by_half_widths`: count **1**, order
  `["SPACING_VIOLATION"]`; full serialized finding has `level="HARD"`,
  `net="A"`, `x=5.0`, `y=0.0`, `clearance=5.0`, and no disposition fields.
  The paired `b_far` case has count **0** (`[]`).

## Change

Edited `tests/test_check3.py` only; no production code changed. All existing
assertions were kept (the three existing detail assertions were kept as exact
dict equality via a local `expected_detail` variable); **no assertions were
removed**.

- `test_larger_threshold_reports_real_spacing_violation`: added full
  `expected_hit` (`kind/message/net/x/y/detail/level`), `hit.to_dict() ==
  expected_hit`, and `[f.to_dict() for f in findings] == [expected_hit]`
  (pins exact list/order and rules out extra findings or extra fields).
- `test_thick_foreign_line_is_copper_contact_not_wider_spacing`: added full
  `expected_hit` (with `level="HARD"`), `f.to_dict() == expected_hit`, and
  `[x.to_dict() for x in findings] == [expected_hit]`.
- `test_spacing_clearance_is_reduced_by_half_widths`: added full
  `expected_serialized` (with `level="HARD"`), `serialized ==
  expected_serialized`, and `[x.to_dict() for x in findings] ==
  [expected_serialized]`; the existing `b_far` empty-findings assertion was
  kept.

## Verification

`tests/test_check3.py` full file after the change:

```
TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check3.py -q
17 passed in 0.29s
```

## Commit

`0c0eb94` test(check3): pin first findings exactly (code only, 1 file,
43 insertions / 5 deletions). The report is committed separately as
`docs: add Round DG report`.

## DH Proposal

Next three detail-only `tests/test_check3.py` tests to probe and pin:
`test_line_to_pad_distance_uses_the_line_half_width` (pure detail-only, no
list closure), `test_overlapping_gnd_track_is_foreign_short` (has len/filter
and pair/tuple assertions but no full-finding dict equality or ordered
findings-list pin), and
`test_near_parallel_wide_tracks_are_short_at_three_mil_centerline` (detail
equality via helper and pair pins, but no full-finding/list closure).
Alternate next queue item: continue through remaining check3 tests with
detail-only or partial pins, same probe-first approach.
