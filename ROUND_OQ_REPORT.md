# Round OQ Report

Queue H seed step 10: check3 `layerId` counted disclosure.
Baseline `eb8c1be`, code commit `6c7f1c7`. No push from the round.
(opencode died silently with zero edits; hand-finished per task book.
Pre-existing modified reports and untracked logs untouched; files
staged by name only. `tools/foreign_lt4_ledger.py` not rerun.)

## Audit: where layerId is consumed

Four read sites in `src/geotruth/check3.py`, all previously
`int(_float(...))`:

- PAD definitions (any doc block, primitive id present): stored as
  pad layer, later mapped to copper layers; not an entry gate
  (element still built, `layers=()` when non-copper). Legal 0
  normalized to `None`.
- LAYER records (PCB only): head-id refs preferred; body `layerId`
  read only as fallback. Defines the copper-layer set, so it gates
  everything downstream. Missing body value read as 0.
- LINE (PCB, netted only): element layer + copper `layers`; not a
  gate (non-copper layer still enters, just layer-incompatible).
- POLY/POUR/FILL (PCB, netted only): entry gate — dropped unless
  the layer is a copper layer.
- Not consumed: VIA (no layerId), ACTIVE_LAYER/ATTR/COMPONENT
  layerId, non-PCB LINE/POLY/LAYER, unnetted LINE/POLY.

## Evidence (before fix)

Fixture `tests/fixtures/pcb_wired/PCB2.epcb2` (12 baseline
elements; 18 LINE of which 7 netted at layer 1, 4 PAD at layer 1),
each record's layerId set to `"1000"` / `True` / `"junk"` / NaN /
missing, plus synthetic netted POUR/LINE and LAYER-fallback records:

- LINE `"1000"` silently layer 1000; `True` silently layer 1
  (copper, fully comparable); `"junk"`/NaN silently layer 0;
  missing/`None` layer `None`. Record enters in all cases.
- PAD `"1000"` layer 1000, `True` layer 1 (= baseline), `"junk"`/
  NaN/missing layer `None`.
- Netted POUR: `"1000"`/`True` (layer 1, not the synthetic copper
  15)/`"junk"`/NaN/missing all silently dropped at the copper gate.
- LAYER body fallback: `"15"` silently registered copper 15;
  `True`/`"junk"`/NaN/missing silently layer 0 (copper 15 never
  registered, dependent POUR dropped). With head refs present the
  body value is ignored entirely.
- Fractional `1.5`/`15.9` silently truncated to 1/15.
- No count anywhere in stats or cli result.

## Fix

`src/geotruth/check3.py` + `src/geotruth/cli.py`, Rounds OH-OP
counted-disclosure pattern:

- New `_layer_id` helper: layer ids are integral in fixtures/layer
  table and compared against the copper set / `MULTI`=12, so only
  non-bool ints and integral finite floats (e.g. `15.0`, unchanged
  from before) are legal. `None`/missing = unset, uncounted.
  Malformed (`"1000"`, `True`, `"junk"`, NaN, `1.5`, ...) falls
  back to each site's existing default and is counted under
  `malformed_layer_id_inputs` (name as proposed; matches the
  `malformed_*_inputs` convention).
- Fallbacks preserve prior junk behavior exactly: PAD `None`
  (junk previously reached `None` via 0-normalization), LINE and
  POLY/POUR/FILL `0` (non-copper; unset stays `None`), LAYER body
  `0` (unset also 0, as before).
- Counting semantics, consumed records only: PAD at definition
  read (same as pad center/size); LAYER body only when actually
  used as fallback (head refs present = not read, not counted);
  LINE only netted and non-degenerate (layer read moved after the
  degenerate check, mirroring width — legal geometry unchanged);
  POLY/POUR/FILL netted records counted even when the malformed
  layer makes the copper gate drop them (entry-gate exception,
  like VIA holeDiameter in Round OO). Unnetted/degenerate/
  non-PCB records are tombstones and never counted.
- cli: key added to the dynamic-key emitter (nonzero only) and the
  check3 stats seed; stats still passed to `check_spacing` only,
  so the double load single-counts.
- Pin test `test_malformed_layer_id_counted_not_guessed` in
  `tests/test_check3.py`, registered in the runner (34 -> 35):
  LINE bad values count 7 with geometry equal to legal layer 0,
  PAD count 4 equal to legal unset, `None`/missing/`1.0` uncounted
  (1.0 geometry = baseline), synthetic POUR gate drop counts 1,
  LAYER body fallback counts 1, tombstones (unnetted, degenerate,
  refs-present, missing LAYER body) count nothing, legal POUR
  `15.0`/LAYER body 15 enter uncounted, cli key nonzero-only and
  single-counted (7).

## Zero case (legal inputs unchanged)

cli check3 on `tests/fixtures/pcb_wired/PCB2.epcb2` (relative
path), `json.dumps(..., sort_keys=True)`: 369 bytes, sha256
`18d10b72499431f68af99e110e6e4e8441abf073de4e872077c0c9acbca0de8f`,
verified before editing and byte-identical after the fix.

## Tests

- `tests/test_check3.py`: 35 passed.
- `tests/test_check3_dedup.py`: 12 passed.
- `tests/test_check4.py`: 27 passed.

## Caveats

- Malformed layerId geometry changes vs before by design:
  `"1000"`/`True`/fractional values no longer guess a layer; the
  record falls back to the site default and the fallback is
  disclosed via the count. Legal inputs are byte-identical.
- Out of scope, still silent: LAYER head-id refs themselves are
  `int()`-coerced without validation; check4 `layerId`/`netName`
  are `str()`-coerced (next OR below); check3 `plated=bool(...)`
  and `netName`/`docType` `str()` coercions.
- A PAD definition that is never linked still counts its malformed
  layerId at read time, consistent with pad center/size/angle.

## Next (OR proposal)

Queue H seed step 11: check4 `layerId` counted disclosure, same
pattern (audit PAD/LINE/POLY read sites in `src/geotruth/check4.py`
where layerId is `str()`-coerced and key-presence gates entry,
before choosing count semantics; check4 zero case per Round OP).
