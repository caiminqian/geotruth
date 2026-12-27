# Round OV Report

Queue H seed step 15: check4 LAYER `layerName` counted
disclosure. Baseline `e1085e4`, code commit `8e76f34`. No push.
Pre-existing modified reports and untracked logs untouched;
code/test staged by name, staged diff verified before commit.

## Audit: where layerName is consumed

One store site in `src/geotruth/check4.py`, previously
`"layerName": str(body.get("layerName", ""))` in the LAYER
branch of `load_pcb`. The LAYER branch is not gated by
`doc_type`; a record is consumed (stored into `layers`) only
when its resolved `layer_id` is non-empty — body `layerId`
validated by `_layer_id`, falling back to the head id's second
part, same intake as `layerType` (OU). Unconsumed records
(no resolvable id) never store or read `layerName`. Duplicate
`layer_id` records overwrite the stored entry (fixture: 169
LAYER records, all consumed, 90 stored layers), but each
consumed record was read, so each counts.

The stored value is not a pure label. Downstream reads use
the stored dict: `_is_copper_source_layer` requires a SIGNAL
layer's normalized `layerName` to start with `inner`;
`_map_copper_layer` matches the Gerber G04 Layer header
(normalized) against it; `_copper_layer_label` uses it for
inner-layer labels; `source_layer_name` / `layer_key`
reporting carries it. Legal values are JSON strings (fixture:
169/169 strings, e.g. Top Layer, SIGNAL Inner1..Inner5);
no non-string `layerName` exists in the fixture. report_html
reads `layerName` independently and is out of scope.

## Evidence (before fix)

Synthetic LAYER records through `load_pcb`, plus fixture
layer 1 / layer 15 (SIGNAL, Inner1):

- SIGNAL layer `layerName` = `123`/`True`/`1.5`/`{"x": 1}`/
  `0`/`False`/`[]` each silently `str()`-coerced to a
  distinct non-inner label (`'123'`, `'True'`, ...): the
  inner copper layer was reclassified as non-copper with no
  count anywhere — `PcbModel` had no layerName counter and
  `coverage` had no such key. `None` coerced to `'None'`,
  missing defaulted `''`, indistinguishable in outcome.
- Correction to the OU proposal's "no non-string coerces to
  an inner-prefixed or header-matching name": list/dict
  wrappers do, via `_normalize_layer_name` stripping
  punctuation — `["Inner1"]` stored `"['Inner1']"`,
  normalized `inner1`, classified copper; `["Top Layer"]`
  normalized `toplayer`, matching a `Top Layer` Gerber
  header. Malformed values could thus also *gain* copper
  classification/mapping by accident, undisclosed.
- TOP layer `layerName` = `123`/`["Top Layer"]` stored
  `'123'`/`"['Top Layer']"`: header mapping silently lost
  (or, for the wrapper, silently kept by accident).

## Fix

`src/geotruth/check4.py` only (cli `check4` delegates to
`check_production`, so the coverage key flows through
unchanged):

- New `_layer_name` helper: legal = string, returned
  verbatim; `None`/missing = unset, uncounted; any other
  non-string value (number, bool, list, dict, NaN,
  including falsy `0`/`False`/`[]`) increments
  `malformed_check4_layer_name_inputs` and falls back
  to `""`.
- `None`/missing reasoning: same convention as prior
  `malformed_*_inputs` rounds, and nothing in the semantics
  proves otherwise — missing previously defaulted to `""`,
  `None` previously coerced to `"None"`, both already meant
  non-copper/unmatched/unset, so there is no distinguishable
  state to disclose separately.
- Classification/mapping outcome is unchanged for every
  scalar non-string (none normalizes to `inner*` or a
  header name); fallback `""` also removes the accidental
  list/dict-wrapper copper/mapping hits above — counted,
  not guessed back. This round otherwise adds disclosure
  only; legal inputs are byte-identical (zero case).
- Key `malformed_check4_layer_name_inputs` (matches
  existing `malformed_check4_*` convention), carried on
  `PcbModel`, emitted in `check_production` result
  `coverage` only when nonzero, following Round OU
  surfacing.
- Counting semantics: once per consumed LAYER record
  (single `load_pcb` pass, no double-load/double-count
  path). Consumed means resolved `layer_id` non-empty
  (body `layerId` or head-id fallback); unconsumed records
  are uncounted. Duplicate `layer_id` records each count
  even though the last write wins for the stored value —
  the superseded record was still read, same as OU.

## Pin test

`test_malformed_check4_layer_name_counted_not_guessed` in
`tests/test_check4.py` (runner count 31 -> 32):

- Base count 0 (169 LAYER records, all strings, 90 stored
  layers), layer 1 `Top Layer`, layer 15 SIGNAL/`Inner1`
  classifies copper.
- Legal strings verbatim, uncounted: Top/Bottom Layer,
  Inner1, `Inner 2`, `inner-3`, custom name, `""`.
- `None`/missing/`""`: uncounted, stored `""`, layers
  identical across the three (unset reference).
- Layer 1 malformed (123/True/1.5/`["Top Layer"]`/
  `{"x": 1}`/NaN/0/False/`[]`): count 1 each, all stored
  layers identical to the unset reference.
- All 169 LAYER records malformed: count 169 (per consumed
  record, not per stored layer), 90 stored, all names `""`.
- Synthetic SIGNAL classification: Inner1/`Inner 2`/
  `inner-3`/INNER4 copper uncounted; legal Signal1/
  Top Layer/`""` non-copper uncounted; malformed 123/
  `["Inner1"]`/True/`{"Inner1": 1}` non-copper, count 1.
- Synthetic Gerber mapping (`_map_copper_layer`, header
  `Top Layer`): legal maps to layer 1 uncounted; malformed
  123/`["Top Layer"]`/True unmapped, count 1.
- Unconsumed uncounted: no resolvable id (missing or
  malformed `layerId` without head fallback; the latter
  still counts layer_id 1); head-id fallback consumption
  counts 1.
- Duplicate `layer_id` both orders: count 1, last write
  wins.
- Coverage key absent on clean input, 1 on layer-1
  mutation, cli delegates with same count.

## Zero case (legal inputs unchanged)

`check_production(tests/fixtures/production, PCB2.epcb2)`
with relative paths, `json.dumps(..., sort_keys=True,
ensure_ascii=False)`: 5233 bytes, sha256
`2e6a60f3364aa92315d9892ab55aea4cf276fde0e409c3dcc51cc0e5ab3e69a4`,
verified before editing and byte-identical after the fix;
coverage has no `malformed_check4_layer_name_inputs` key
(and no other malformed key).

## Tests

- `tests/test_check4.py`: 32 passed.
- `tests/test_check3.py`: 35 passed.
- `tests/test_check3_dedup.py`: 12 passed.

## Caveats

- Malformed layerName behavior is unchanged by design for
  scalars (layer stays non-copper/unmapped); list/dict
  wrappers lose their accidental normalized hits. The only
  other change is disclosure. A malformed `layerName`
  still breaks SIGNAL copper classification and Gerber
  header mapping — counted, not guessed back.
- `PAD_NET` `padNet`, ATTR `key`/`parentId`/`value`, PAD
  `num`, and head/body `id` fields in check4 remain
  `str()`-coerced; check3 `plated=bool(...)`/`netName`/
  `docType`/`layerType` and report_html `layerName`/
  `layerType` remain unvalidated.

## Next (OW proposal)

Queue H seed step 16: check4 `PAD_NET` `padNet` counted
disclosure. It is the smallest remaining substantive step:
one store site (`str(body.get("padNet") or "")`, consumed
only when `doc_type == "PCB"` and the head id has >= 4
parts), and the stored value is the pad's net label joining
pads to nets for pour/track reconciliation, so a malformed
non-string silently becomes a distinct net label (falsy
values silently empty) with no disclosure — the OS netName
pattern on the pad side. Legal strings verbatim;
`None`/missing uncounted per convention; non-string
counted, fallback `""`, dynamic key
`malformed_check4_pad_net_inputs`, same zero-case check.
