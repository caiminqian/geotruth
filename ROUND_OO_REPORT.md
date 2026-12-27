# Round OO Report

Queue H seed step 8: check4 VIA fields counted disclosure.
Baseline `7d6cc0a`, code commit `c48a61b`. No push.
(opencode died silently 3 times with no edits; hand-finished per task book.)

## Evidence (before fix)

Synthetic mutation of the 1 VIA record in
`tests/fixtures/pcb_wired/PCB2.epcb2` (holeDiameter 20,
center (200, -185) mil; model via ((5.08, -4.699), 0.508) mm),
each field set to `"1000"` / `True` / `"junk"` / NaN, via `load_pcb`:

- `holeDiameter="1000"` silently accepted (diameter 25.4 mm);
  `True` as 0.0254 mm; `"junk"`/NaN silently fell back to 0.0 and
  the whole VIA was dropped by the existing `diameter <= 0` filter.
- `centerX`/`centerY="1000"` silently accepted as 25.4 mm; `True`
  as 0.0254 mm; `"junk"`/NaN silently fell back to 0.0.
- No count anywhere: `PcbModel` had no such field.

## Fix

`src/geotruth/check4.py` only (cli `check4` delegates to
`check_production`, so the coverage keys flow through unchanged):

- New thin helpers `_via_center` / `_via_hole` follow the Round
  OH-ON pattern: strict finite non-bool JSON number, `None` = unset
  uncounted, malformed falls back to existing default 0.0 and is
  counted per field.
- Keys (split, as proposed): `malformed_check4_via_center_inputs`
  (per coordinate) and `malformed_check4_via_hole_inputs`.
- Counts carried on `PcbModel` (new fields, default 0) and emitted
  in `check_production` result `coverage` only when nonzero,
  following `malformed_check4_position_inputs` surfacing (Round ON).
- Entry semantics: only `doc_type == "PCB"` VIA records are read.
  `holeDiameter` is the entry gate: a malformed value falls back to
  0.0 and the record is dropped by the existing `<= 0` filter, but
  the malformation is counted — counting only records that enter
  would make the hole key permanently 0 and the drop invisible.
  Center fields are counted only when the record actually enters
  the model (legal holeDiameter > 0); a legal `holeDiameter <= 0`
  record with malformed center counts nothing.
- Pin test `test_malformed_check4_via_fields_counted_not_guessed`
  in `tests/test_check4.py`: all four bad values give center count
  2 with via geometry equal to legal-zero-center, hole count 1
  with vias empty (equal to legal-zero-hole), all-fields-bad gives
  [0, 1] (gate first); `None` gives [0, 0]; legal hole 0 with junk
  center gives [0, 0]; coverage keys absent on clean input, each
  present alone on its mutation. Runner auto-collects `test_*`,
  printed count 25 -> 26.

## Zero case (legal inputs unchanged)

`check_production(tests/fixtures/production, PCB2.epcb2)` with
relative paths, `json.dumps(..., sort_keys=True,
ensure_ascii=False)`: 5233 bytes, sha256
`2e6a60f3364aa92315d9892ab55aea4cf276fde0e409c3dcc51cc0e5ab3e69a4`,
identical before and after the fix (verified before editing;
absolute paths embed the path strings and give a different blob).

## Tests

- `tests/test_check4.py`: 26 passed.
- `tests/test_check3.py`: 34 passed.
- `tests/test_check3_dedup.py`: 12 passed.

## Caveats

- Out of scope, still silent `_float`: check4 LINE
  endpoints/width; check3 layerId. `tools/foreign_lt4_ledger.py`
  not rerun.
- Malformed holeDiameter geometry changes vs before by design:
  `"1000"`/`True` no longer guess a diameter; the VIA is dropped
  (same as legal 0) and the drop is disclosed via the hole count.
  Legal inputs are byte-identical (zero case above).

## Next (OP proposal)

Queue H seed step 9: check4 LINE fields counted disclosure
(startX/startY/endX/endY/width), same pattern; then check3
layerId.
