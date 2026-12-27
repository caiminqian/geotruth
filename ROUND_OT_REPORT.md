# Round OT Report

Queue H seed step 13: check4 DOCHEAD `docType` counted
disclosure. Baseline `d97fc13`, code commit `290d38b`. No push.
Pre-existing modified reports and untracked logs untouched;
code/test staged by name, staged diff verified before commit.

## Audit: where docType is consumed

One read site in `src/geotruth/check4.py`, previously
`doc_type = str(body.get("docType", ""))` in `load_pcb`. Unlike
the label-only fields of prior rounds it is a whole-document
value gate: `doc_type == "PCB"` admits COMPONENT, PAD_NET, VIA,
LINE, ARC/CARC and POUR/FILL/POLY records; each DOCHEAD record
re-gates the records that follow it (multi-document files:
fixture `tests/fixtures/pcb_wired/PCB2.epcb2` has 7 DOCHEADs —
PCB x1, FOOTPRINT x2, SYMBOL x2, DEVICE x2, all strings).
LAYER, ATTR and PAD records are not gated by `doc_type`
(pads still vanish downstream when COMPONENT is gated out,
since pad instances are built per component). META records
carry a numeric `docType` (fixture: `2` x2) that check4 never
reads; only DOCHEAD `docType` is consumed. Legal values are
JSON strings; no non-string DOCHEAD `docType` exists in the
fixture corpus.

## Evidence (before fix)

Fixture PCB2, synthetic mutations of the PCB DOCHEAD through
`load_pcb` (base: components=2, pads=4, vias=1, lines=7,
pours=0, holes=1, layers=90):

- PCB `docType` = `123`/`True`/`1.5`/`["PCB"]`/`{"x": 1}`/`0`/
  `False`/`[]` each silently `str()`-coerced to a distinct
  non-PCB label and disabled every gated record:
  components/pads/vias/lines/pours/holes all 0, layers still
  90 (LAYER ungated). Indistinguishable from legal
  `"FOOTPRINT"`, `""`, `None` or missing — no count anywhere:
  `PcbModel` had no docType counter and `coverage` had no
  such key.
- Synthetic DOCHEAD `123`/`["PCB"]` before a LINE: line
  dropped; a later legal `"PCB"` DOCHEAD re-admits following
  records (per-document gating confirmed).

## Fix

`src/geotruth/check4.py` only (cli `check4` delegates to
`check_production`, so the coverage key flows through unchanged):

- New `_doc_type` helper: legal = string, returned verbatim;
  `None`/missing = unset, uncounted; any other non-string
  value (number, bool, list, dict, NaN, including falsy
  `0`/`False`/`[]`) increments
  `malformed_check4_doc_type_inputs` and falls back to `""`.
- `None`/missing reasoning: same convention as prior
  `malformed_*_inputs` rounds, and nothing in the semantics
  proves otherwise — missing previously defaulted to `""`,
  `None` previously coerced to `"None"`, both already meant
  non-PCB/unset, so there is no distinguishable state to
  disclose separately.
- Gate outcome is unchanged for every input: no non-string
  JSON value `str()`-coerces to `"PCB"`, so fallback `""`
  closes the gate exactly as the coerced label did. This
  round adds disclosure only; no record admission changes.
- Key `malformed_check4_doc_type_inputs` (matches existing
  `malformed_check4_*` convention), carried on `PcbModel`,
  emitted in `check_production` result `coverage` only when
  nonzero, following Round OS surfacing.
- Counting semantics: once per consumed DOCHEAD record
  (single `load_pcb` pass, no double-load/double-count
  path). Every DOCHEAD is consumed — it sets the gate for
  following records — so malformed values count even in
  non-PCB documents and even when a later DOCHEAD supersedes
  them; META `docType` is never read and never counted.

## Pin test

`test_malformed_check4_doc_type_counted_not_guessed` in
`tests/test_check4.py` (runner count 29 -> 30):

- Base count 0 (7 string DOCHEADs; numeric META `docType`
  unread), lines=7, components=2.
- Legal `"FOOTPRINT"` reference: gate closed, uncounted,
  layers identical to base.
- PCB DOCHEAD malformed (123/True/1.5/["PCB"]/{"x": 1}/NaN/
  0/False/[]): count 1 each, gated records identical to the
  legal non-PCB reference, layers unchanged.
- `None`/missing/`""`: uncounted, same gated-empty state.
- All 7 DOCHEADs malformed: count 7 (per-record, not
  per-file).
- Multi-document synthetic: malformed-then-PCB admits only
  the second LINE (count 1); PCB-then-malformed admits only
  the first (count 1); two malformed DOCHEADs count 2, no
  admission; FOOTPRINT-then-PCB uncounted.
- Coverage key absent on clean input, 1 on PCB-DOCHEAD
  mutation, cli delegates with same count.

## Zero case (legal inputs unchanged)

`check_production(tests/fixtures/production, PCB2.epcb2)` with
relative paths, `json.dumps(..., sort_keys=True,
ensure_ascii=False)`: 5233 bytes, sha256
`2e6a60f3364aa92315d9892ab55aea4cf276fde0e409c3dcc51cc0e5ab3e69a4`,
verified before editing and byte-identical after the fix;
coverage has no `malformed_check4_doc_type_inputs` key.

## Tests

- `tests/test_check4.py`: 30 passed.
- `tests/test_check3.py`: 35 passed.
- `tests/test_check3_dedup.py`: 12 passed.

## Caveats

- Malformed docType behavior is unchanged by design (gate
  stays closed); the only change is disclosure. Legal inputs
  are byte-identical (zero case). A malformed DOCHEAD still
  disables its document's PCB records — counted, not guessed
  back to PCB.
- `PAD_NET` `padNet`, LAYER `layerType`/`layerName`, ATTR
  `key`/`parentId`/`value`, PAD `num`, and head/body `id`
  fields in check4 remain `str()`-coerced; check3
  `plated=bool(...)`/`netName`/`docType` remain unvalidated.

## Next (OU proposal)

Queue H seed step 14: check4 LAYER `layerType` counted
disclosure. It is the smallest remaining substantive step:
one store site (`str(body.get("layerType", ""))` in the LAYER
branch), but the stored value is a classification gate, not a
label — `layerType.casefold()` in (`top`/`bottom`/`signal`) or
`inner*` decides FILL/POLY pour candidacy and
`_is_copper_source_layer`, so a malformed non-string silently
reclassifies a copper layer as non-copper with no disclosure.
Legal strings verbatim; `None`/missing uncounted per
convention; non-string counted, fallback `""` (classification
unchanged: no non-string coerces to a copper type). Audit
which LAYER records are consumed (only when resolved
`layer_id` is non-empty) for counting scope, same zero-case
check. `layerName` stays a separate later step.
