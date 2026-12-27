# Round OM Report

Queue H seed step 6: check4 PAD fields counted disclosure.
Baseline `0d3c8fb`, code commit `99ffaa2`. No push.

## Evidence (before fix)

Synthetic mutation of the 4 PAD records in
`tests/fixtures/pcb_wired/PCB2.epcb2` (head `{"type":"PAD","id":...}`,
body `centerX/centerY`, `defaultPad{width,height}`, `hole`), each field
set to `"1000"` / `True` / `"junk"` / NaN, via `load_pcb`:

- `centerX="1000"` silently accepted as 1000 (first pad centre_mil
  x 87.191 -> 1057.531); `True` as 1 (58.531); `"junk"`/NaN silently
  fell back to 0 (57.531). Same pattern for `centerY`.
- `defaultPad width="1000"` -> width_mm 25.4; `True` -> 0.0254;
  `"junk"`/NaN -> 0.0. Same for `height`.
- `hole width/height="1000"` -> hole_diameter_mm 25.4 and holes
  1 -> 5; `True` -> 0.0254; `"junk"`/NaN -> hole vanished.
- No count anywhere: `PcbModel` had no such fields.

## Fix

`src/geotruth/check4.py` only (cli `check4` delegates to
`check_production`, so coverage keys flow through unchanged):

- `_transform_angle` gains a `key` parameter (default unchanged);
  new thin helpers `_pad_center` / `_pad_size` / `_pad_hole_size`
  follow the Round OH/OI pattern: strict finite non-bool JSON number,
  `None` = unset uncounted, malformed falls back to existing default
  0.0 and is counted per field.
- Keys (check4-distinct, check3 owns `malformed_pad_*`):
  `malformed_check4_pad_center_inputs`,
  `malformed_check4_pad_size_inputs`,
  `malformed_check4_pad_hole_inputs`.
- Counts carried on `PcbModel` (new fields, default 0) and emitted in
  `check_production` result `coverage` only when nonzero, following
  `malformed_rotation_inputs` surfacing.
- Only PAD records entering `pads_raw` (pad_id present) are counted;
  hole fields only when `hole` is a dict (existing branch semantics).
- Pin test `test_malformed_check4_pad_fields_counted_not_guessed` in
  `tests/test_check4.py`: all four bad values give [8, 8, 8] with
  geometry equal to legal-zero; `None` gives [0, 0, 0]; stripped
  pad_id gives [0, 0, 0]; non-dict hole gives [8, 8, 0]; coverage keys
  absent on clean input, [8, 8, 8] on mutated. Runner auto-collects
  `test_*`, printed count 23 -> 24.

## Zero case (legal inputs unchanged)

`check_production(tests/fixtures/production, PCB2.epcb2)`,
`json.dumps(..., sort_keys=True, ensure_ascii=False)`:
5233 bytes, sha256
`2e6a60f3364aa92315d9892ab55aea4cf276fde0e409c3dcc51cc0e5ab3e69a4`,
identical before and after the fix (matches the OM log measurement).

## Tests

- `tests/test_check4.py`: 24 passed.
- `tests/test_check3.py`: 34 passed.
- `tests/test_check3_dedup.py`: 12 passed.

## Caveats

- Out of scope, still silent `_float`: check4 COMPONENT x/y, VIA
  (holeDiameter/centerX/centerY), LINE endpoints/width; check3
  layerId. `tools/foreign_lt4_ledger.py` not rerun.
- `defaultPad` itself non-dict still coerces to `{}` (fields then
  unset/uncounted); only field values are disclosed this round.

## Next (ON proposal)

Queue H seed step 7: check4 COMPONENT x/y counted disclosure
(`malformed_check4_position_inputs`), same pattern; then VIA, LINE,
or check3 layerId.
