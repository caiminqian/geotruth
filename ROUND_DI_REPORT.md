# Round DI Report

## Baseline

Starting HEAD observed at task start: `e0e7c81` (docs: add Round DH report).

```
TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check3.py -q
17 passed in 0.46s
```

Scope: only `tests/test_check3.py`; no production change.

## Probe

Each of the three DI-named tests was probed via
`/dev/shm/geotruth-tmp/probe_di.py` in two separate Python processes, dumping
sorted full serialized findings (`[f.to_dict() for f in findings]`,
`sort_keys=True`, `ensure_ascii=False`) plus count, kind list, and order.
Both outputs per scenario were byte-identical (`cmp` exit 0):

- `test_near_parallel_track_envelope_is_spacing_violation_not_short`
  (scenario `envelope`): count **1**, kinds `["SPACING_VIOLATION"]`, order
  single finding; level `HARD`, net `$1N1`, x `143.6`, y `-185.0`,
  clearance `3.0`, threshold `6.0`, center_b `[120.0, -198.0]`, full
  disposition predicate. sha256
  `e463c3cadb479f6914bd85d5d1933a845d8845b19bf40f63683a2cfcacd90a75`
  (1,260 B).
- `test_foreign_net_short_detail_exact_kind_and_fields` (scenario `short`):
  count **1**, kinds `["FOREIGN_NET_SHORT"]`, order single finding; level
  `HARD`, net `A`, x `5.0`, y `0.0`, clearance `-1.0`, center_b
  `[5.0, 3.0]`. sha256
  `eb8d3c1c65d8833a0e6e70d4cfa47ece128ef3e5bafddd933d33a2cb64a9c25a`
  (574 B).
- `test_spacing_violation_detail_exact_kind_and_fields` (scenario `spacing`):
  count **1**, kinds `["SPACING_VIOLATION"]`, order single finding; level
  `HARD`, net `A`, x `5.0`, y `0.0`, clearance `5.0`, center_b
  `[5.0, 7.0]`. sha256
  `56c0eb3edea880a6db3ac21a8059bd5325082778f6c6c36e245ae1b6e69f5537`
  (581 B).

## Change

Edited `tests/test_check3.py` only; no production code changed. Existing
assertions were kept (existing detail dict equality literals were bound to
`expected_*_detail` variables and still asserted); **no assertions were
removed**. The existing scalar `hit.kind` / `hit.level` / `hit.severity` /
`normalize_level` / `net` / `x` / `y` checks were also kept; only the added
full `to_dict()` equality and ordered findings-list equality would make some
of them redundant, and they were left in place intentionally.

- `test_near_parallel_track_envelope_is_spacing_violation_not_short`: added
  `expected_serialized` with
  `kind/level/net/x/y/detail/message`, plus `hit.to_dict() ==
  expected_serialized` and `[f.to_dict() for f in findings] ==
  [expected_serialized]`. Existing detail/message/pair-filter assertions
  remain.
- `test_foreign_net_short_detail_exact_kind_and_fields`: added
  `expected_detail` and `expected_serialized` (full `to_dict()` shape:
  `kind/level/net/x/y/detail/message`), plus `serialized ==
  expected_serialized` and `[f.to_dict() for f in findings] ==
  [expected_serialized]`.
- `test_spacing_violation_detail_exact_kind_and_fields`: added
  `expected_detail` and `expected_serialized` (full `to_dict()` shape:
  `kind/level/net/x/y/detail/message`), plus `serialized ==
  expected_serialized` and `[f.to_dict() for f in findings] ==
  [expected_serialized]`.

## Verification

`tests/test_check3.py` full file after the change:

```
TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check3.py -q
17 passed in 0.29s
```

Direct runner also passed (`17 check3 tests passed`).

## Commit

`a5696ce` test(check3): pin envelope findings exactly (code only, 1 file,
51 insertions / 13 deletions). The report is committed separately as
`docs: add Round DI report`.

## DJ Proposal

Continue through remaining `tests/test_check3.py` tests with detail-only or
partial pins, same probe-first approach:

1. `test_wide_tracks_beyond_centerline_bbox_still_use_the_copper_envelope`
   (only `len(findings) == 1` and `kind` pinned; no full serialized finding
   or ordered list closure).
2. `test_spacing_bands_split_foreign_clearance_at_four_and_six_mil`
   (only band summary counters pinned; no findings/detail or list-order
   closure for the two generated findings).
3. `test_spacing_bands_do_not_absorb_other_dispositions` (only zero band
   counters pinned; no assertion on the generated multi-label finding's
   serialized dict/order).

Alternate next queue item: pin the CLI summary tests
(`test_cli_check3_returns_findings_and_summary` full finding dict and
`spacing_bands` equality, and `test_cli_check3_accepts_pour_clearance_option`
summary/detail closure).
