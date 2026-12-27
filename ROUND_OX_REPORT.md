# Round OX Report

Queue H seed step 17: check4 ATTR Designator `value` counted
disclosure. Baseline `d6a6f68`, code commit `e73e6db`. No push.
Pre-existing modified reports and untracked logs untouched;
code/test staged by name, staged diff verified before commit.

## Audit: where Designator value is consumed

One store site in `src/geotruth/check4.py`, previously
`designator_attrs.setdefault(parent, str(body.get("value")
or ""))` in the `ATTR` branch of `load_pcb`. A record is
consumed only when `parent` (`str(body.get("parentId") or
"")`) is non-empty and `key` (`str(body.get("key", ""))`)
equals `"Designator"`. Unlike `PAD_NET`, `ATTR` has no doc
gate: records under a non-PCB doc or before any `DOCHEAD`
are stored and join a later PCB component (verified
synthetically). `setdefault` means the first Designator
record per parent wins; later duplicates are read but
discarded. A consumed record whose parent never joins a
component is still stored and read.

The stored value becomes `ComponentSource.designator` when
the component joins, gated by `if not designator: continue`
— empty drops the component and therefore its pads. It is
the identity joining BOM/PnP reconciliation
(`_designator_component`, designator sets) and pad
attribution (`PadSource.designator`, finding `designator`
fields). Legal values are JSON strings (fixture: 29/29 ATTR
records all string key/parentId/value; 6 Designator values
R?/LED?/U?/?/D1/R1, only D1/R1 consumed — the other 4 have
empty parentId). check1/check2/inject read Designator
independently and are out of scope.

## Evidence (before fix)

Synthetic minimal board (PCB `DOCHEAD`, COMPONENT, ATTR
Designator, PAD, PAD_NET) through `load_pcb`:

- `value` = `123`/`True`/`1.5`/`["R1"]`/`{"x": 1}` each
  silently `str()`-coerced to a distinct designator
  (`'123'`, `'True'`, `'1.5'`, `"['R1']"`, `"{'x': 1}"`)
  on the component and its pad, with no count anywhere —
  `PcbModel` had no designator-value counter and
  `coverage` had no such key.
- Falsy `0`/`False`/`[]` silently became `""` and the
  whole component (and pad) was dropped by the
  `if not designator` gate, also undisclosed.
- `None`, missing, and `""` all stored `""` and dropped
  the component (the `or ""` already erased any
  distinction).
- Duplicates: first wins (`R1` then `R2` -> `R1`;
  `123` then `R2` -> `'123'`; `""`/`0` then `R2` ->
  dropped, later legal record cannot rescue).
- Unconsumed: non-Designator key, empty/missing/`None`
  parentId stored nothing. ATTR under FOOTPRINT or before
  `DOCHEAD` was stored and joined a later PCB component.

## Fix

`src/geotruth/check4.py` only (cli `check4` delegates to
`check_production`, so the coverage key flows through
unchanged), mirroring the Round OW `padNet` pattern:

- New `_designator_value` helper: legal = string, returned
  verbatim; `None`/missing = unset, uncounted; any other
  non-string value (number, bool, list, dict, NaN,
  including falsy `0`/`False`/`[]`) increments
  `malformed_check4_designator_value_inputs` and falls
  back to `""`.
- `None`/missing reasoning: same convention as prior
  `malformed_*_inputs` rounds, and here semantics prove
  nothing otherwise — the old `str(... or "")` mapped
  `None`, missing, and `""` to the identical stored `""`
  with the identical component drop, so there is no
  distinguishable state to disclose separately.
- Key `malformed_check4_designator_value_inputs` (matches
  existing `malformed_check4_*` convention), carried on
  `PcbModel`, emitted in `check_production` result
  `coverage` only when nonzero, following Round OW
  surfacing.
- Counting semantics: once per consumed ATTR record
  (single `load_pcb` pass, no double-load/double-count
  path). Consumed means non-empty parentId and
  `key == "Designator"`, in any doc (no doc gate);
  unconsumed records are uncounted. A superseded duplicate
  counts — it was read before `setdefault` discarded it,
  same read-but-discarded rule as OW's overwritten
  records — and consumed-but-unlinked records count.
- Behavior change beyond disclosure, by design: a truthy
  malformed value now falls back to `""` and drops the
  component (and its pads) instead of becoming a distinct
  coerced designator; falsy malformed already dropped it.
  A malformed first record stores `""`, so a later legal
  duplicate still cannot rescue the component
  (`setdefault` unchanged). Counted, not guessed back.
- Legal inputs byte-identical (zero case below).

## Pin test

`test_malformed_check4_designator_value_counted_not_guessed`
in `tests/test_check4.py` (runner count 33 -> 34):

- Base count 0 (29 ATTR, 6 Designator values, 2 consumed;
  components D1/R1, 4 pads).
- Legal strings verbatim, uncounted: R1, R2, R?, custom
  ref; `""` uncounted, R1 component+pads drop, D1 stays.
- `None`/missing/`""`: uncounted, identical dropped-R1
  state (unset reference).
- R1 record malformed (123/True/1.5/`["R1"]`/`{"x": 1}`/
  NaN/0/False/`[]`): count 1 each, state identical to
  unset — component-drop fallback pinned explicitly.
- All 6 Designator records malformed: count 2 (only the
  consumed D1/R1; 4 empty-parent records uncounted), no
  components/pads.
- Synthetic linked pad: legal R1 uncounted; unset trio
  uncounted and dropped; malformed 123/`["R1"]`/True/0/
  False/`[]` count 1, dropped.
- Duplicates/setdefault: R1+R2 first wins count 0;
  R1+123 count 1, R1 kept (superseded duplicate counts);
  123+R2 count 1, dropped (fallback `""` stored, no
  rescue); 123+456 count 2, dropped; `""`/`None`/missing
  first + R2 count 0, dropped.
- Unconsumed uncounted: key `Value`, non-string key,
  parentId `""`/`None`/0/False/missing.
- Consumed but unlinked (ghost parent): count 1.
- No doc gate: FOOTPRINT-doc and pre-`DOCHEAD` Designator
  records consumed — legal joins later PCB component,
  malformed counts 1 and drops it.
- Coverage key absent on clean input, 1 on R1 mutation,
  cli delegates with same count.

## Zero case (legal inputs unchanged)

`check_production(tests/fixtures/production, PCB2.epcb2)`
with relative paths, `json.dumps(..., sort_keys=True,
ensure_ascii=False)`: 5233 bytes, sha256
`2e6a60f3364aa92315d9892ab55aea4cf276fde0e409c3dcc51cc0e5ab3e69a4`,
verified before editing and byte-identical after the fix;
coverage has no `malformed_check4_designator_value_inputs`
key (and no other malformed key).

## Tests

- `tests/test_check4.py`: 34 passed.
- `tests/test_check3.py`: 35 passed.
- `tests/test_check3_dedup.py`: 12 passed.

## Caveats

- Malformed Designator behavior changes by design from a
  distinct coerced designator to `""` (component and pads
  dropped); the only other change is disclosure. A
  malformed value still loses the component from BOM/PnP
  reconciliation and pad attribution — counted, not
  guessed back, and a later legal duplicate cannot rescue
  it under unchanged `setdefault` semantics.
- ATTR `key`/`parentId`, PAD `num`, and head/body `id`
  fields in check4 remain `str()`-coerced; check1/check2/
  inject Designator, check3 `plated=bool(...)`/`netName`/
  `docType`/`layerType`, and report_html `layerName`/
  `layerType` remain unvalidated.

## Next (OY proposal)

Queue H seed step 18: check4 PAD `num` counted
disclosure. It is the smallest remaining substantive
step: one store site (`"number": str(body.get("num",
""))` in the `PAD` branch, consumed only when pad id is
non-empty; fixture 4/4 PAD `num` strings), and the stored
value is the fallback pad number (`number or
str(raw["number"])`) deciding pad attribution in findings
when the PAD_NET link carries no number, so a malformed
non-string silently becomes a distinct pad number with no
disclosure. Legal strings verbatim; non-string counted,
fallback `""`, dynamic key
`malformed_check4_pad_num_inputs`, same zero-case check.
Note for OY: unlike the `or ""` fields, missing defaults
to `""` but `None` currently coerces to `"None"` — decide
and pin whether `None` counts as malformed or unset, and
that fallback `""` only matters when the link number is
also empty.
