# Round OU Report

Queue H seed step 14: check4 LAYER `layerType` counted
disclosure. Baseline `10ea585`, code commit `5e0d926`. No push.
Pre-existing modified reports and untracked logs untouched;
code/test staged by name, staged diff verified before commit.

## Audit: where layerType is consumed

One store site in `src/geotruth/check4.py`, previously
`"layerType": str(body.get("layerType", ""))` in the LAYER
branch of `load_pcb`. The LAYER branch is not gated by
`doc_type`; a record is consumed (stored into `layers`) only
when its resolved `layer_id` is non-empty — body `layerId`
validated by `_layer_id`, falling back to the head id's second
part. Unconsumed records (no resolvable id) never store or read
`layerType`. Duplicate `layer_id` records overwrite the stored
entry (fixture: 169 LAYER records, all consumed, 90 stored
layers), but each consumed record was read, so each counts.

The stored value is a classification gate, not a label. All
downstream reads use the stored dict: FILL/POLY pour candidacy
(`casefold()` in top/bottom/signal or `inner*`),
`_is_copper_source_layer` (top/bottom/inner*, plus signal with
an inner `layerName`), `_copper_layer_label` (top/bottom side),
and `source_layer_type` / `layer_key` reporting. Legal values
are JSON strings (fixture: TOP/BOTTOM/SIGNAL x32/CUSTOM x30/
TOP_SILK etc., all strings); no non-string `layerType` exists
in the fixture corpus. check3 and report_html read `layerType`
independently and are out of scope for this round.

## Evidence (before fix)

Fixture PCB2 layer 1 (`TOP`, Top Layer) mutated through
`load_pcb`, plus a synthetic PCB FILL on layer 1:

- `layerType` = `123`/`True`/`1.5`/`["TOP"]`/`{"x": 1}`/`0`/
  `False`/`[]` each silently `str()`-coerced to a distinct
  non-copper label (`'123'`, `'True'`, `"['TOP']"`, ...): the
  TOP copper layer was reclassified as non-copper with no
  count anywhere — `PcbModel` had no layerType counter and
  `coverage` had no such key.
- Synthetic FILL: legal `TOP` entered pours (1); malformed
  `123` was silently skipped from pour candidacy (pours 0,
  pour_uncovered 0), indistinguishable from legal `TOP_SILK`,
  `None` (coerced to `'None'`) or missing (`''`).
- Unconsumed records confirmed: LAYER with no body `layerId`
  and no head-id second part stored nothing; malformed
  `layerId` (`"junk"`, no head id) stored nothing (layer_id
  counter 1); missing body `layerId` with head id
  `["LAYER",7]` was consumed via fallback and stored `'123'`.

## Fix

`src/geotruth/check4.py` only (cli `check4` delegates to
`check_production`, so the coverage key flows through unchanged):

- New `_layer_type` helper: legal = string, returned verbatim;
  `None`/missing = unset, uncounted; any other non-string
  value (number, bool, list, dict, NaN, including falsy
  `0`/`False`/`[]`) increments
  `malformed_check4_layer_type_inputs` and falls back to `""`.
- `None`/missing reasoning: same convention as prior
  `malformed_*_inputs` rounds, and nothing in the semantics
  proves otherwise — missing previously defaulted to `""`,
  `None` previously coerced to `"None"`, both already meant
  non-copper/unset, so there is no distinguishable state to
  disclose separately.
- Classification outcome is unchanged for every input: no
  non-string JSON value `str()`-coerces to top/bottom/signal/
  inner*, so fallback `""` classifies non-copper exactly as
  the coerced label did. This round adds disclosure only; no
  pour candidacy or copper-layer classification changes.
- Key `malformed_check4_layer_type_inputs` (matches existing
  `malformed_check4_*` convention), carried on `PcbModel`,
  emitted in `check_production` result `coverage` only when
  nonzero, following Round OT surfacing.
- Counting semantics: once per consumed LAYER record (single
  `load_pcb` pass, no double-load/double-count path).
  Consumed means resolved `layer_id` non-empty (body `layerId`
  or head-id fallback); unconsumed records are uncounted.
  Duplicate `layer_id` records each count even though the
  last write wins for the stored value — the superseded
  record was still read, same as superseded DOCHEADs in OT.

## Pin test

`test_malformed_check4_layer_type_counted_not_guessed` in
`tests/test_check4.py` (runner count 30 -> 31):

- Base count 0 (169 LAYER records, all strings, 90 stored
  layers), layer 1 `TOP`.
- Legal strings verbatim, uncounted: TOP/BOTTOM/SIGNAL/
  INNER1/top (copper) and TOP_SILK/CUSTOM (non-copper).
- `None`/missing/`""`: uncounted, stored `""`, layers
  identical across the three (unset reference).
- Layer 1 malformed (123/True/1.5/["TOP"]/{"x": 1}/NaN/
  0/False/[]): count 1 each, all stored layers identical to
  the unset reference.
- All 169 LAYER records malformed: count 169 (per consumed
  record, not per stored layer), 90 stored, all types `""`.
- Synthetic FILL candidacy: TOP/BOTTOM/SIGNAL/INNER1 admit
  the pour uncounted; legal TOP_SILK skips uncounted;
  malformed 123/["TOP"]/True skip identically but count 1.
- Unconsumed uncounted: no resolvable id (missing or
  malformed `layerId` without head fallback; the latter still
  counts layer_id 1); head-id fallback consumption counts 1.
- Duplicate `layer_id` both orders: count 1, last write wins.
- Coverage key absent on clean input, 1 on layer-1 mutation,
  cli delegates with same count.

## Zero case (legal inputs unchanged)

`check_production(tests/fixtures/production, PCB2.epcb2)` with
relative paths, `json.dumps(..., sort_keys=True,
ensure_ascii=False)`: 5233 bytes, sha256
`2e6a60f3364aa92315d9892ab55aea4cf276fde0e409c3dcc51cc0e5ab3e69a4`,
verified before editing and byte-identical after the fix;
coverage has no `malformed_check4_layer_type_inputs` key.

## Tests

- `tests/test_check4.py`: 31 passed.
- `tests/test_check3.py`: 35 passed.
- `tests/test_check3_dedup.py`: 12 passed.

## Caveats

- Malformed layerType behavior is unchanged by design (layer
  stays non-copper); the only change is disclosure. Legal
  inputs are byte-identical (zero case). A malformed
  `layerType` still drops its FILL/POLY pour candidates and
  copper-layer mapping — counted, not guessed back to copper.
- `PAD_NET` `padNet`, LAYER `layerName`, ATTR
  `key`/`parentId`/`value`, PAD `num`, and head/body `id`
  fields in check4 remain `str()`-coerced; check3
  `plated=bool(...)`/`netName`/`docType`/`layerType` and
  report_html `layerType` remain unvalidated.

## Next (OV proposal)

Queue H seed step 15: check4 LAYER `layerName` counted
disclosure. It is the smallest remaining substantive step:
one store site (`str(body.get("layerName", ""))`, same LAYER
branch, same consumed-record scope as OU), but the stored
value is not a pure label — `_is_copper_source_layer` requires
an inner-prefixed `layerName` for SIGNAL layers to count as
copper, and `_map_copper_layer` matches Gerber headers against
it, so a malformed non-string silently breaks copper
classification/mapping with no disclosure. Legal strings
verbatim; `None`/missing uncounted per convention; non-string
counted, fallback `""` (classification unchanged: no
non-string coerces to an inner-prefixed or header-matching
name), same zero-case check.
