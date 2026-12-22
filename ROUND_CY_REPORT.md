# Round CY Report

## Baseline

Starting commit: `4ac7bf3` (docs: add Round CX report).

```
TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check4.py -q
23 passed in 0.53s
```

## Probe

Ran `/tmp/opencode/probe_cy.py` in two separate processes over a copied
fixture pack with `Gerber_BottomLayer.GBL` rewritten by the same
`inject_bottom_pad` transform as
`test_bottom_copper_pad_stroke_is_checked_after_layer_mapping`, then dumped
`extras[0]` as sorted JSON (`sort_keys=True, indent=2, ensure_ascii=False,
allow_nan=True`; float `inf` therefore serializes as `Infinity`). Hash is over
the JSON text plus trailing newline.

- Both processes byte-identical: sha256
  `71f584bfb532e5566e99b55548e32429dac238367b5f113e53c1172723907a9f`.
- Values match the Round CX proposal exactly:
  - `detail`: `layer` `BOTTOM:Bottom Layer`, `match_mode`
    `pad-stroke-endpoints`, `nearest_source_distance_mm` `Infinity`
    (`float("inf")`), `point_mm` `[1.0, 0.0]`, `source` `gerber`.
  - `kind`: `GERBER_PAD_EXTRA`.
  - `message`: `底层 Gerber Pad stroke 端点没有对应的源工程焊盘（1.000,0.000 mm）`.
  - `net`: `None`; `x`: `1.0`; `y`: `0.0`.

## Change

Edited `tests/test_check4.py` only; no production code changed.

- `test_bottom_copper_pad_stroke_is_checked_after_layer_mapping` (now
  L479-493): kept the existing `len(extras) == 1` and detail layer asserts,
  and replaced the partial `detail` dict assertion with the full exact
  `extras[0] == {...}` finding dict pin from the CX proposal (including
  `kind`, `message`, `net`, `x`, `y`, and `float("inf")`).

## Verification

`tests/test_check4.py` full file after the change:

```
TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check4.py -q
23 passed in 0.50s
```

## Commit

`ed17c36` test(check4): pin bottom pad extra finding exactly (code only).

## Audit for Round CZ

Remaining weaker/partial pins in `tests/test_check4.py` after Round CY:

- `test_extra_drill_hole_exact_kind_severity_detail_and_message` (L721-751)
  and `test_missing_drill_hole_exact_kind_severity_detail_and_message`
  (L789-819) pin every field individually and assert
  `result["findings"] == [hit]`, but never a single full-dict equality
  `hit == {...}`.
- `test_extra_drill_hole_is_reported` (L702-718) pins only
  `extras[0]["detail"]["center_mm"] == [1.0, 1.0]` plus counts.
- `test_deleted_drill_holes_reports_missing` (L637-660) pins only two
  `detail` fields (`source_center_mm`, `nearest_drill_distance_mm is None`).
- `test_moved_drill_holes_reports_missing_and_extra` (L663-680) pins only the
  ordered `kinds` list, not either finding dict.
- `test_deleting_bom_line_reports_missing_device` (L250-261),
  `test_extra_pick_place_designator_is_reported` (L384-395), and
  `test_small_pick_place_deviation_is_reported` (L309-327) pin only `detail`
  (plus duplicate deviation assert in the last), while their dedicated
  exact-field tests exist separately but also lack a full-dict equality pin.

## CZ Proposal

Next: promote `test_extra_drill_hole_exact_kind_severity_detail_and_message`
and `test_missing_drill_hole_exact_kind_severity_detail_and_message` to full
single-finding dict equality pins (`hit == {...}` while keeping the
`result["findings"] == [hit]` and field asserts), verifying each exact dict
via a two-process sorted-JSON probe first. Then tighten
`test_moved_drill_holes_reports_missing_and_extra` to pin both the missing and
extra finding dicts (and optionally add full-dict pins to
`test_extra_drill_hole_is_reported` / the BOM/PnP dedicated tests).
