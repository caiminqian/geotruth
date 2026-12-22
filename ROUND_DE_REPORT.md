# Round DE Report

## Baseline

Starting commit: `a277385` (docs: add Round DD report).

```
TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check4.py -q
23 passed in 0.36s
```

## Probe

Ran `/dev/shm/geotruth-tmp/probe_de.py` in two separate processes over the two
Gerber exact-field mutation scenarios, dumping the full `result["findings"]`
list with `json.dumps(..., sort_keys=True, ensure_ascii=False)`. Both process
outputs were byte-identical (`cmp` exit 0; both sha256
`22d57c38b7f2ae947bbe061c94bd2e03286d1507e85baa7e4b43f91106cc0a6f`).

- Extra top pad injection (`test_gerber_pad_extra_...` mutation): exactly **1**
  finding total — `GERBER_PAD_EXTRA`, `net` `None`, `x` `1.0`,
  `y` `-5.82807`; `detail`: `source` `gerber`, `layer` `TOP:Top Layer`,
  `point_mm` `[1.0, -5.82807]`, `nearest_source_distance_mm` `0.292077`,
  `match_mode` `pad-stroke-endpoints`; `message`:
  `顶层 Gerber Pad stroke 端点没有对应的源工程焊盘（1.000,-5.828 mm）`.
  List kinds: `["GERBER_PAD_EXTRA"]`.
- Shifted top pad endpoint (`test_gerber_pad_missing_...` mutation): exactly
  **2** findings total, in order `["GERBER_PAD_EXTRA", "GERBER_PAD_MISSING"]`
  (EXTRA first, then MISSING; note the DD report prose listed them as
  "MISSING + EXTRA", the actual list order is EXTRA then MISSING):
  1. `GERBER_PAD_EXTRA`, `net` `None`, `x` `4.59956`, `y` `-5.82807`;
     `detail`: `layer` `TOP:Top Layer`, `match_mode` `pad-stroke-endpoints`,
     `nearest_source_distance_mm` `0.100001`, `point_mm` `[4.59956, -5.82807]`,
     `source` `gerber`; `message`:
     `顶层 Gerber Pad stroke 端点没有对应的源工程焊盘（4.600,-5.828 mm）`.
  2. `GERBER_PAD_MISSING`, `net` `GND`, `x` `4.499559199999999`,
     `y` `-5.82806556`; `detail`: `designator` `D1`, `pad` `2`, `net` `GND`,
     `layer` `TOP:Top Layer`, `source_center_mm` `[4.499559, -5.828066]`,
     `nearest_gerber_endpoint_mm` `[4.59956, -5.82807]`, `nearest_distance_mm`
     `0.100001`, `match_mode` `pad-stroke-endpoints`; `message`:
     `顶层 Gerber 缺少 D1 2 焊盘（源中心 4.500,-5.828 mm）`.

The extra scenario pins both the full hit dict and the full findings list
(`result["findings"] == [hit]`); the missing scenario pins the full missing hit
dict and the complete two-element findings list exactly (including order).

## Change

Edited `tests/test_check4.py` only; no production code changed. All existing
individual-field assertions were kept.

- `test_gerber_pad_extra_exact_kind_severity_detail_and_message` (L634): added
  `assert result["findings"] == [hit]` and `assert hit == {...}` with the
  complete `GERBER_PAD_EXTRA` dict.
- `test_gerber_pad_missing_exact_kind_severity_detail_and_message` (L895): added
  `assert hit == {...}` with the complete `GERBER_PAD_MISSING` dict and pinned
  `result["findings"] == [GERBER_PAD_EXTRA dict, hit]` exactly, including the
  two-element order (EXTRA first, MISSING second).

## Verification

`tests/test_check4.py` full file after the change:

```
TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check4.py -q
23 passed in 0.49s
```

## Commit

`6e0efdc` test(check4): pin Gerber pad findings exactly (code only). The
report is committed separately as `docs: add Round DE report`.

## Audit for Round DF

All ten finding kinds covered by check4 now have a dedicated exact-field test
with full-dict equality and full findings-list pinning (BOM missing/extra, PnP
deviation/missing/extra, Gerber pad missing/extra, drill hole missing/extra).
Dedicated finding-exact pinning for check4 is therefore exhausted. Remaining
weaker/partial pins in `tests/test_check4.py`:

- Scenario detail-only tests (explicitly left untouched this round):
  - `test_deleting_bom_line_reports_missing_device` (L250): pins
    `BOM_DEVICE_MISSING` `detail` and zero extras; no total count / full-dict
    pin (dedicated exact test owns full dict + `result["findings"] == [hit]`).
  - `test_small_pick_place_deviation_is_reported` (L327): pins only `detail`
    plus a redundant duplicate `deviation_mm` assert; no findings-count or
    full-dict pin (owned by the dedicated exact test).
  - `test_extra_pick_place_designator_is_reported` (L430): pins only `detail`
    and zero missing; no total-count / full-dict pin (owned by the dedicated
    exact test).
- Shifted-top-pad scenario missing branch:
  - `test_shifted_top_pad_endpoint_in_copied_zip_is_reported` (L475): pins full
    dict for `GERBER_PAD_EXTRA` but only `detail` for `GERBER_PAD_MISSING`, and
    does not assert the full two-element findings list/order. Both full dicts
    are now owned by the dedicated exact tests (the missing exact test also
    pins the list order `[EXTRA, MISSING]`).
- Scenario list-closure gaps (no unexpected-extra-finding check):
  - `test_bottom_copper_pad_stroke_is_checked_after_layer_mapping` (L516):
    full `GERBER_PAD_EXTRA` dict, but no `result["findings"] == [hit]` /
    total-count assertion.
  - `test_top_pad_findings_are_not_duplicated` (L586): full dicts for
    `missing[0]` and `extras[0]`, but no full-list equality pin (mutation is
    the same one as the missing exact test, which now pins the full list).

### Round DF Proposal

Next small step (one focused edit round, code commit then report):

1. Probe and close the remaining scenario-level list-closure gaps without
   duplicating dicts: add full findings-list equality pins to
   `test_shifted_top_pad_endpoint_in_copied_zip_is_reported`,
   `test_bottom_copper_pad_stroke_is_checked_after_layer_mapping`, and
   `test_top_pad_findings_are_not_duplicated` (assert exact list/order and
   `total_findings` where relevant), keeping existing assertions.
2. Decide policy for the three BOM/PnP scenario detail-only tests: either add
   `result["findings"] == [expected_hit]` checks (reusing the dedicated exact
   dicts) or explicitly document them as integration-only checks delegated to
   the exact-field tests; remove the redundant `deviation_mm` assert in
   `test_small_pick_place_deviation_is_reported` if touched.
3. If scenario-level additions are considered out of scope, check4 pinning is
   exhausted: close check4 and move to the next queue item (next test file /
   finding-kind audit).
