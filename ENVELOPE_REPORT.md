# Copper-envelope distance for check③ (LINE half-width)

- Status: in progress; much of this report is staged before the corpus rerun.
- Scope: only the unfinished LINE copper-envelope part of GeoTruth LINE check③.
- Baseline: `reports/corpus15-20261219.json`, 15 boards, `min_spacing=6.0 mil`,
  `pour_clearance=6.0 mil`, raw HARD 10,811, `foreign_net_hard` 501, SHORT 0.
- Prior partial work is preserved: `_line_half_width` and the LINE-aware
  `_element_bbox` (centerline bbox expanded by half a width) are already
  present; this work does not revert them.

## 1. Change

`check3._distance` now returns copper-envelope clearance for pairs that include
a `Segment`. The underlying centerline primitives are unchanged:

- Segment-Segment: centerline segment distance minus both half-widths.
- Segment-Circle (both orientations): segment-circle annulus gap minus the
  segment half-width.
- Segment-Polygon (both orientations): segment-polygon distance minus the
  segment half-width.
- Circle-Circle, Polygon-Circle, Circle-Polygon, Polygon-Polygon: unchanged.

A zero width keeps the historical centerline result. `_line_half_width` returns
`max(0.0, width) / 2.0`, so a missing width is not treated as an invented
copper sheet. The candidate bbox was expanded by the same half-width, so a
contact whose centerline distance exceeds the coarse threshold is not lost
before the precise distance test.

No threshold was changed. `_distance` is the shared geometry function; the
POUR composition still uses `_pour_containment_margin`, which already
subtracts `LINE.width / 2` separately and does not call `_distance`. That
separate subtraction is not duplicated there.

## 2. Mutation tests

`tests/test_check3.py` adds direct seeded geometry cases:

1. Two foreign horizontal lines whose centerlines are 3 mil apart and whose
   widths are 4 mil each. The straight-line centerline distance is greater
   than zero but less than the sum of half-widths (4 mil), so the copper
   envelopes overlap. The pair must yield `FOREIGN_NET_SHORT` at HARD.
2. Two foreign parallel lines 7 mil apart, each 2 mil wide. The centerline
   distance is 7 mil; the copper-envelope clearance is 7 - 1 - 1 = 5 mil,
   which is a `SPACING_VIOLATION` at the unchanged 6 mil threshold. The old
   centerline-only value would have been 7 mil and passed.

These tests exercise a true overlap planted in object form; they do not rely
on a fixture-wide parser mutation to teach the sign.

## 3. Test suite

Pending full retrace; see the final revision below.

## 4. Fifteen-board rerun

Pending; see final revision.

## 5. Documentation

Pending; see final revision.

## 定稿（主代理手工收尾，2026-12-20）
- LINE 铜包络（扣半宽）后 15 板复跑：raw HARD 10,811 → 24,100；foreign_net_hard 501 → 2,377；FOREIGN_NET_SHORT 仍为 0。
- 结论：中心线口径确实高估 clearance，包络口径下间距候选翻倍，但仍无一条异网接触/重叠，SHORT=0 在真铜口径下成立。
- 全部测试脚本绿。README/验收表口径须同步新数字（下一轮）。
