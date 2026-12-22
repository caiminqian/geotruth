# Round DH Report

## Baseline

Starting HEAD observed at task start: `faa3727` (docs: add Round DG report).

```
TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check3.py -q
17 passed in 1.91s
```

Scope: only `tests/test_check3.py`; no production change.

## Probe

The three next detail-only / partial tests named in the DG proposal were
probed via `/dev/shm/geotruth-tmp/probe_dh.py`, each scenario run in two
separate Python processes and dumped as sorted full serialized findings
(`[f.to_dict() for f in findings]`, `sort_keys=True`, `ensure_ascii=False`)
with count, kind list, and order. Both outputs were byte-identical (`cmp`
exit 0; both sha256
`8e8f852e5ca2efd3b5536456ed1c4a4a823cf7dee408e4845d33d8fc50c64043`,
8,983 bytes).

- `test_line_to_pad_distance_uses_the_line_half_width`: count **1**, order
  `["SPACING_VIOLATION"]`; level `HARD`, net `BUS`, x `5.0`, y `5.0`,
  clearance `3.0`, full detail with pad/line centers and disposition fields.
  The paired `farther` case has count **0** (`[]`).
- `test_overlapping_gnd_track_is_foreign_short`: count **2**, order
  `["FOREIGN_NET_SHORT", "FOREIGN_NET_SHORT"]`; findings arrive in clearance
  order **-2.2 then -10.0** (`x=87.2, y=-207.2` then `x=143.6, y=-185.0`),
  both with multi-label co-island disposition fields.
- `test_near_parallel_wide_tracks_are_short_at_three_mil_centerline`:
  count **2**, order `["FOREIGN_NET_SHORT", "FOREIGN_NET_SHORT"]`; findings
  arrive in clearance order **-2.2 then -7.0** (`x=87.2, y=-207.2` then
  `x=143.6, y=-185.0`), both with multi-label co-island disposition fields
  and `center_b=[105.0, -188.0]`.

## Change

Edited `tests/test_check3.py` only; no production code changed. Existing
assertions were kept (existing detail dict equality literals were bound to
`expected_*_detail` variables and still asserted); **no assertions were
removed**.

- `test_line_to_pad_distance_uses_the_line_half_width`: added
  `expected_serialized` with `kind/level/net/x/y/detail/message`, plus
  `hit.to_dict() == expected_serialized` and
  `[f.to_dict() for f in findings] == [expected_serialized]`.
- `test_overlapping_gnd_track_is_foreign_short`: added full
  `expected_first` / `expected_second` dicts and their detail dicts, plus
  `first.to_dict()` / `second.to_dict()` equality and
  `[f.to_dict() for f in findings] == [expected_first, expected_second]`
  (pins exact observed list order; the existing `by_clearance` and pair
  assertions remain).
- `test_near_parallel_wide_tracks_are_short_at_three_mil_centerline`: added
  full `expected_near` / `expected_other` dicts via
  `_expected_gnd_short_detail`, plus `near.to_dict()` / `other.to_dict()`
  equality and `[f.to_dict() for f in findings] == [expected_other,
  expected_near]` (pins exact observed list order; existing pair/filter and
  detail assertions remain).

## Verification

`tests/test_check3.py` full file after the change:

```
TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check3.py -q
17 passed in 0.32s
```

Direct runner also passed (`17 check3 tests passed`).

## Commit

`bdc160c` test(check3): pin next findings exactly (code only, 1 file,
81 insertions / 12 deletions). The report is committed separately as
`docs: add Round DH report`.

## DI Proposal

Next three `tests/test_check3.py` tests with detail-only or partial pins,
same probe-first approach:

1. `test_near_parallel_track_envelope_is_spacing_violation_not_short`
   (exact `hit.detail` and scalar pins, but no full-finding equality or
   ordered findings-list closure).
2. `test_foreign_net_short_detail_exact_kind_and_fields` (serialized detail
   and scalar fields pinned, but no full `to_dict()` finding equality or
   ordered list closure).
3. `test_spacing_violation_detail_exact_kind_and_fields` (serialized detail
   and scalar fields pinned, but no full `to_dict()` finding equality or
   ordered list closure).

Alternate next queue item: continue through remaining check3 tests with
partial pins (e.g. `test_wide_tracks_beyond_centerline_bbox_still_use_the_copper_envelope`,
the spacing-band tests, and CLI summary tests), same probe-first approach.
