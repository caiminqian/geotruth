# Round ON Report

Queue H seed step 7: check4 COMPONENT x/y counted disclosure.
Baseline `d48a772`, code commit `2ee89b2`. No push.
(opencode died silently with no edits; hand-finished per task book.)

## Evidence (before fix)

Synthetic mutation of the 2 COMPONENT records in
`tests/fixtures/pcb_wired/PCB2.epcb2` (D1 at (206.676, -229.4494),
R1 at (57.531, -229.4494)), x and y each set to `"1000"` / `True` /
`"junk"` / NaN, via `load_pcb`:

- `x=y="1000"` silently accepted as 1000.0 for both components;
  `True` as 1.0; `"junk"`/NaN silently fell back to 0.0.
- No count anywhere: `PcbModel` had no such field.

## Fix

`src/geotruth/check4.py` only (cli `check4` delegates to
`check_production`, so the coverage key flows through unchanged):

- New thin helper `_component_position` follows the Round OH-OM
  pattern: strict finite non-bool JSON number, `None` = unset
  uncounted, malformed falls back to existing default 0.0 and is
  counted per coordinate.
- Key: `malformed_check4_position_inputs`.
- Count carried on `PcbModel` (new field, default 0) and emitted in
  `check_production` result `coverage` only when nonzero, following
  `malformed_check4_pad_*` surfacing from Round OM.
- Only COMPONENT records entering the model are counted (existing
  filters: `doc_type == "PCB"` and non-empty component_id).
- Pin test `test_malformed_check4_position_inputs_counted_not_guessed`
  in `tests/test_check4.py`: all four bad values give count 4
  (2 COMPONENT x 2 coordinates) with component+pad geometry equal to
  legal-zero; `None` gives 0; stripped component_id gives 0;
  coverage key absent on clean input, 4 on mutated. Runner
  auto-collects `test_*`, printed count 24 -> 25.

## Zero case (legal inputs unchanged)

`check_production(tests/fixtures/production, PCB2.epcb2)` with
relative paths, `json.dumps(..., sort_keys=True,
ensure_ascii=False)`: 5233 bytes, sha256
`2e6a60f3364aa92315d9892ab55aea4cf276fde0e409c3dcc51cc0e5ab3e69a4`,
identical before and after the fix (verified before editing;
absolute paths embed the path strings and give a different blob).

## Tests

- `tests/test_check4.py`: 25 passed.
- `tests/test_check3.py`: 34 passed.
- `tests/test_check3_dedup.py`: 12 passed.

## Caveats

- Out of scope, still silent `_float`: check4 VIA
  (holeDiameter/centerX/centerY), LINE endpoints/width; check3
  layerId. `tools/foreign_lt4_ledger.py` not rerun.
- COMPONENT records without a Designator ATTR still enter
  `components_raw` and are counted (same entry-point semantics as
  rotation/mirror and Round OM PAD), though they are dropped from
  the final components dict.

## Next (OO proposal)

Queue H seed step 8: check4 VIA fields counted disclosure
(holeDiameter/centerX/centerY), same pattern; then LINE, or
check3 layerId.
