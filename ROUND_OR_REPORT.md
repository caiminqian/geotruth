# Round OR Report

Queue H seed step 11: check4 `layerId` counted disclosure.
Baseline `d80217d`, code commit `03de464`. No push, no
`tools/foreign_lt4_ledger.py` rerun. Pre-existing modified reports
and untracked logs untouched; code/test staged by name.

## Audit: where layerId is consumed

Four read sites in `src/geotruth/check4.py`, all previously
`str()`-coerced:

- LAYER (all docs): body `layerId` preferred, head id `parts[1]`
  fallback; builds `layers` map used to map Gerber copper layers.
  Not an entry gate: record registers under its label (or is skipped
  only when the resolved label is empty). Fixture: 60 PCB LAYER body
  ints 1..60 + 109 FOOTPRINT LAYERs with body `layerId` missing
  (fallback head ids).
- PAD (PCB definitions): stored as `layer_id`, later matched against
  mapped layer ids; not an entry gate (definition enters `pads_raw`;
  linked pads enter model `pads`). Fixture: 4 PADs at int 1.
- LINE (PCB): key presence (`layerId` + 4 endpoints) gates entry;
  value only labels/matches mapped layers (unmapped disclosure).
  Missing key drops the record (tombstone). Fixture: 7 netted LINEs
  at int 1.
- POUR/FILL/POLY (PCB candidates): `layerId is None` or missing
  `path` yields layer `""` (uncovered); value only attributes the
  layer. Not an entry gate: candidate still enters. With `path`
  absent layerId is not consumed. Fixture has no PCB pour records
  (pours=0); probes use a synthetic PCB FILL.
- Not consumed: VIA (no layerId), ATTR/COMPONENT/ACTIVE_LAYER,
  non-PCB LINE/POLY/FILL. Legal values in fixture/parser are JSON
  ints; no fractional/bool/string layerId exists in the corpus.

## Evidence (before fix)

Fixture `tests/fixtures/pcb_wired/PCB2.epcb2`, synthetic mutations
through `load_pcb`:

- LINE `"1000"`/`True`/`"junk"`/NaN silently became distinct layer
  labels `'1000'`/`'True'`/`'junk'`/`'nan'`; missing key dropped the
  record (7 -> 6 lines, no disclosure); `None` became `'None'`.
- PAD `"1000"`/`True`/`"junk"`/NaN silently became `'1000'`/
  `'True'`/`'junk'`/`'nan'` (all 4 still enter); missing key `''`;
  `None` `'None'`.
- LAYER malformed body value silently registered a distinct layer
  key (`'1000'`/`'True'`/`'junk'`/`'nan'`); missing body fell back
  to head id.
- Synthetic PCB FILL `"1000"`/`True`/`"junk"`/NaN entered pours
  labelled `'1000'`/`'True'`/`'junk'`/`'nan'`; missing/`None`
  counted as uncovered 1.
- No count anywhere: `PcbModel` had no layerId counter and
  `coverage` had no such key.

## Fix

`src/geotruth/check4.py` only (cli `check4` delegates to
`check_production`, so the coverage key flows through unchanged):

- New `_layer_id` helper follows Round OQ check3 `_layer_id`:
  legal = non-bool int or integral finite float (`1.0` -> canonical
  `"1"`, matching int corpus semantics); `None`/missing = unset,
  uncounted; malformed (`"1000"`, `True`, `"junk"`, NaN, `1.5`, ...)
  increments `malformed_check4_layer_id_inputs` and falls back to
  each site's existing default/chain.
- Key `malformed_check4_layer_id_inputs` (matches existing
  `malformed_check4_*` convention; no renaming needed).
- Count carried on `PcbModel`, emitted in `check_production`
  result `coverage` only when nonzero, following
  `malformed_check4_line_*` surfacing (Round OP).
- Fallbacks: LAYER -> head-id chain (existing body-missing default,
  else `""`); PAD -> `""` (existing missing-key default); LINE ->
  `""` (unset; key-presence gate unchanged, malformed still enters);
  PCB POUR/FILL/POLY with path -> `""` (uncovered, same as legal
  unset); `path` absent means layerId unconsumed/uncounted.
- Counting semantics: LAYER per record read; PAD per definition with
  pad_id (same as other PAD fields); LINE only netted records that
  pass key-presence entry gate (missing-key tombstone uncounted;
  layerId is not a value entry gate so no dropped-record exception);
  PCB POUR/FILL/POLY only when path present and layerId non-None.
- Pin test `test_malformed_check4_layer_id_counted_not_guessed` in
  `tests/test_check4.py`: LINE bad x7 counts 7 equal legal unset,
  missing key drops to 6 uncounted; PAD bad x4 counts 4 equal legal
  unset; LAYER bad counts 1 with layer table identical (head
  fallback), missing/None/`1.0` uncounted; synthetic PCB FILL bad
  counts 1 uncovered equal unset, path-missing uncounted; coverage
  key absent clean, nonzero 7 dirty, cli delegates same. Runner
  count 27 -> 28.

## Zero case (legal inputs unchanged)

`check_production(tests/fixtures/production, PCB2.epcb2)` with
relative paths, `json.dumps(..., sort_keys=True, ensure_ascii=False)`:
5233 bytes, sha256
`2e6a60f3364aa92315d9892ab55aea4cf276fde0e409c3dcc51cc0e5ab3e69a4`,
verified before editing and byte-identical after the fix.

## Tests

- `tests/test_check4.py`: 28 passed.
- `tests/test_check3.py`: 35 passed.
- `tests/test_check3_dedup.py`: 12 passed.

## Caveats

- Malformed layerId behavior changes by design: bad values no longer
  invent distinct layer labels; they fall back to the site default
  and are disclosed. Legal inputs are byte-identical (zero case).
- LAYER head-id refs themselves remain `str()`-coerced without
  validation (out of scope, same as Round OQ caveat).
- check4 `netName` remains `str()`-coerced, and check3
  `plated=bool(...)`/`netName`/`docType` remain unvalidated.
- A LAYER record with malformed body layerId counts even if its
  fallback label duplicates another layer entry (record is consumed).

## Next (OS proposal)

Queue H seed step 12: check4 `netName` counted disclosure on
consumed LINE/POUR/POLY/FILL records (currently `str(... or "")`,
silently accepts non-string/malformed values; audit value gates vs
labels before fixing), same counted-disclosure pattern and zero-case
check.
