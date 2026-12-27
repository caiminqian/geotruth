# Round OP Report

Queue H seed step 9: check4 LINE fields counted disclosure.
Baseline `8fd30a0`, code commit `f5947fe`. No push.
(opencode died silently with no edits; hand-finished per task book.)

## Evidence (before fix)

Synthetic mutation of the first of 7 LINE records in
`tests/fixtures/pcb_wired/PCB2.epcb2` (start (27.9, -229.4) mil,
width 10 mil; model start (0.70866, -5.82676) mm, width 0.254 mm),
each field set to `"1000"` / `True` / `"junk"` / NaN, via `load_pcb`:

- `startX="1000"` silently accepted (25.4 mm); `True` as 0.0254 mm;
  `"junk"`/NaN silently fell back to 0.0. Same for the other
  endpoints (shared `_float` path).
- `width="1000"` silently accepted (25.4 mm); `True` as 0.0254 mm;
  `"junk"`/NaN silently fell back to 0.0, record still in model.
- No count anywhere: `PcbModel` had no such field.
- Entry gate probed: missing `startX` key drops the record
  (7 -> 6 lines, tombstone); missing `width` key still enters
  with width 0.0.

## Fix

`src/geotruth/check4.py` only (cli `check4` delegates to
`check_production`, so the coverage keys flow through unchanged):

- New thin helpers `_line_endpoint` / `_line_width` follow the
  Round OH-OO pattern: strict finite non-bool JSON number,
  `None` = unset uncounted, malformed falls back to existing
  default 0.0 and is counted per field.
- Keys (split, as proposed; natural here because endpoints are
  per-coordinate geometry while width is a single sizing field,
  mirroring the VIA center/hole split):
  `malformed_check4_line_endpoint_inputs` (per coordinate) and
  `malformed_check4_line_width_inputs`.
- Counts carried on `PcbModel` (new fields, default 0) and emitted
  in `check_production` result `coverage` only when nonzero,
  following `malformed_check4_via_*` surfacing (Round OO).
- Entry semantics: only `doc_type == "PCB"` LINE records with
  `layerId` + all four endpoint keys present enter the model, and
  only those are counted. Unlike VIA `holeDiameter`, no LINE
  field is a value gate: a malformed endpoint/width falls back to
  0.0 and the record still enters, so there is no dropped-record
  counting exception to make — counting non-entering records would
  instead charge tombstones (e.g. junk `width` on a record missing
  `startX` counts nothing). Missing `width` key reads as `None`:
  enters at 0.0, uncounted.
- Pin test `test_malformed_check4_line_fields_counted_not_guessed`
  in `tests/test_check4.py` (mutates first LINE only): all four bad
  values give endpoint count 4 with geometry equal to
  legal-zero-endpoints, width count 1 with geometry equal to
  legal-zero-width, all-fields-bad gives [4, 1] (no gate ordering,
  contrast VIA); `None` gives [0, 0]; missing `startX` + junk
  `width` gives 6 lines and [0, 0]; missing `width` gives [0, 0];
  coverage keys absent on clean input, each present alone on its
  mutation. Runner auto-collects `test_*`, printed count 26 -> 27.

## Zero case (legal inputs unchanged)

`check_production(tests/fixtures/production, PCB2.epcb2)` with
relative paths, `json.dumps(..., sort_keys=True,
ensure_ascii=False)`: 5233 bytes, sha256
`2e6a60f3364aa92315d9892ab55aea4cf276fde0e409c3dcc51cc0e5ab3e69a4`,
identical before and after the fix (verified before editing;
absolute paths embed the path strings and give a different blob).

## Tests

- `tests/test_check4.py`: 27 passed.
- `tests/test_check3.py`: 34 passed.
- `tests/test_check3_dedup.py`: 12 passed.

## Caveats

- Out of scope, still silent: check3 layerId (next OQ below);
  check4 LINE `layerId`/`netName` are `str()`-coerced, not
  numerically validated. `tools/foreign_lt4_ledger.py` not rerun.
- Malformed LINE geometry changes vs before by design:
  `"1000"`/`True` no longer guess a coordinate/width; the field
  falls back to 0.0 (same as legal 0) and the fallback is
  disclosed via the counts. Legal inputs are byte-identical
  (zero case above).

## Next (OQ proposal)

Queue H seed step 10: check3 layerId counted disclosure, same
pattern (audit which records' layerId is actually consumed and
whether it gates entry before choosing count semantics).
