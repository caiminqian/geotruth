# Round PA Report

Queue H seed step 20: check4 PAD_NET head-id
component segment `parts[1]` counted disclosure.
Baseline `c56888b`, code commit `5202e11`.
No push. Pre-existing modified reports and untracked
logs untouched; code/test staged by name, staged diff
verified before commit. (An earlier interrupted run
had left only the `PcbModel` field + comment
uncommitted; the rest was completed on top of it.)

## Audit: where the component segment is consumed

One read site in `src/geotruth/check4.py`, previously
`str(parts[1])` in the `PAD_NET` branch of `load_pcb`,
where `parts = _json_id(rec.head.get("id"))` parses
the head id as a JSON list. The branch is consumed
only in a PCB doc (`doc_type == "PCB"`) with
`len(parts) >= 4`; extra parts beyond 4 still
consume. The value is the component join key:
`pad_nets[str(parts[3])] = (component, number, net)`,
and later `components.get(component_id)` decides
which component a pad link attaches to (no match:
pad dropped). Last write wins per pad id, so a later
record overwrites an earlier link for the same pad.
A consumed record whose pad/component never joins is
still read and stored.

Legal values are JSON strings (fixture: 4/4 PAD_NET
component segments strings, joining D1/R1). `None`
adjudication: unset, uncounted — uniform with every
prior `malformed_*_inputs` round, and `"None"` was
only a `str()` artifact, not a real component id, so
it joins `""` as unset (the one behavior change for
`None` is that artifact disappearing). Missing/short
handling: a head id with < 4 parts, a missing or
unparseable head id (`_json_id` returns `[]`), a
non-PCB doc, or a record before any PCB `DOCHEAD`
never reaches the segment — unconsumed, uncounted,
same rule as the Round OW `padNet` gate on the same
branch.

## Evidence (before fix)

Synthetic minimal board (PCB `DOCHEAD`, COMPONENT
whose id equals the coerced segment, ATTR
Designator, PAD, PAD_NET) through `load_pcb`:

- Segment `123`/`True`/`1.5`/`["comp1"]`/`{"x": 1}`
  each silently `str()`-coerced to a distinct
  component (`'123'`, `'True'`, `'1.5'`,
  `"['comp1']"`, `"{'x': 1}"`) and false-joined the
  component with that id, pad attached, with no
  count anywhere (the new field existed but stayed
  0; `coverage` had no such key).
- Falsy `0`/`False`/`[]` and `None` likewise became
  `"0"`/`"False"`/`"[]"`/`"None"` (no `or ""` here)
  and false-joined same-named components; NaN
  became `"nan"` and joined component `"nan"`.
- Legal `"comp1"` joined; `""`/`"ghost"` joined
  nothing, pad dropped.
- A legal link overwritten by a later malformed
  segment (`123`) silently lost the pad.
- Short head id / FOOTPRINT doc: record unconsumed,
  no pad.

## Fix

`src/geotruth/check4.py` only (cli `check4` delegates
to `check_production`, so the coverage key flows
through unchanged), mirroring the Round OW/OZ
pattern:

- New `_pad_net_component_id` helper: legal =
  string, returned verbatim; `None` = unset,
  uncounted (see adjudication above); any other
  non-string segment (number, bool, list, dict, NaN,
  including falsy `0`/`False`/`[]`) increments
  `malformed_check4_pad_net_component_id_inputs`
  and falls back to `""`.
- Key `malformed_check4_pad_net_component_id_inputs`
  (matches existing `malformed_check4_*` convention),
  carried on `PcbModel`, emitted in
  `check_production` result `coverage` only when
  nonzero, following Round OW/OZ surfacing.
- Counting semantics: once per consumed PAD_NET
  record (single `load_pcb` pass, no double-load/
  double-count path). Consumed means PCB doc and
  head id >= 4 parts; non-PCB, short-id,
  missing/unparseable-head-id, and pre-`DOCHEAD`
  records are unconsumed and uncounted. A
  last-write-overwritten earlier record counts — it
  was read before the overwrite, same
  read-but-discarded rule as OW/OY — and
  consumed-but-unlinked records count. A
  double-malformed record (segment and `padNet` both
  malformed) counts both once: both are read
  independently on a consumed record and the link
  is still stored (unlike ATTR `parentId`, whose
  `""` fallback leaves the Designator value
  unconsumed).
- Behavior change beyond disclosure, by design: a
  malformed segment now falls back to `""` (link
  attaches to no component, pad dropped) instead of
  a distinct coerced component that could false-join
  a same-named component; `None` likewise stops
  joining a component literally named `"None"`.
  Because the malformed record still stores (segment
  `""`), it overwrites an earlier legal link for
  the same pad, and a later legal record can rescue
  the join. Counted, not guessed back.
- Legal inputs byte-identical (zero case below).

## Pin test

`test_malformed_check4_pad_net_component_id_counted_not_guessed`
in `tests/test_check4.py` (runner count 36 -> 37):

- Base count 0 (4 PAD_NET, all string segments;
  pads D1/R1 x `1`/`2`).
- Fixture mutation on the GND record: legal ghost
  segment uncounted, D1 pad `2` drops; `""`/`None`
  uncounted, identical dropped state (unset
  reference).
- Malformed (123/True/1.5/`["comp1"]`/`{"x": 1}`/
  NaN/0/False/`[]`): count 1 each, state identical
  to unset.
- Per-record: all 4 PAD_NET records malformed
  counts 4, no pads, components intact.
- Synthetic linked board: legal joins, legal
  ghost/`""`/`None` uncounted no pad, malformed
  count 1 no pad.
- False-join pinned: component id `"123"` joins
  legal `"123"` but int `123` counts 1 and does not
  join; `True`/`0` vs `"True"`/`"0"` likewise;
  `None` vs component `"None"` uncounted, no join.
- Duplicates (last write wins): legal+malformed
  count 1, pad lost (malformed stores `""`);
  malformed+legal count 1, legal rescues;
  malformed+malformed count 2; `None`+legal
  uncounted rescue; legal+`None` uncounted, pad
  lost.
- Unconsumed uncounted: FOOTPRINT doc, short head
  id (2-3 parts), missing/junk/unparseable head id,
  pre-`DOCHEAD` record.
- Consumed but unlinked (no PAD/component): count
  1. Extra head-id parts (>= 5) still consume:
  malformed counts 1, legal joins.
- Double-malformed: segment count 1 and `padNet`
  count 1.
- Coverage key absent on clean input, 1 on fixture
  mutation, cli delegates with same count.

## Zero case (legal inputs unchanged)

`check_production(tests/fixtures/production, PCB2.epcb2)`
with relative paths, `json.dumps(..., sort_keys=True,
ensure_ascii=False)`: 5233 bytes, sha256
`2e6a60f3364aa92315d9892ab55aea4cf276fde0e409c3dcc51cc0e5ab3e69a4`,
verified before editing and byte-identical after the
fix; coverage has no
`malformed_check4_pad_net_component_id_inputs` key
(and no other malformed key).

## Tests

- `tests/test_check4.py`: 37 passed.
- `tests/test_check3.py`: 35 passed.
- `tests/test_check3_dedup.py`: 12 passed.

## Caveats

- Malformed segment behavior changes by design from
  a distinct coerced component (possibly
  false-joining a same-named component) to
  link-attaches-to-nothing; a malformed segment
  still loses the pad (and overwrites an earlier
  legal link for that pad) — counted, not guessed
  back. `None` segment likewise stops joining a
  component named `"None"`, uncounted as unset.
- PAD_NET head-id number/pad-id parts
  (`parts[2]`/`parts[3]`), LAYER head-id layer part,
  ATTR `key` (pure gate), and head/body `id` fields
  in check4 remain `str()`-coerced; check2/check3
  `num`, check1/check2/inject Designator, check3
  `plated=bool(...)`/`netName`/`docType`/`layerType`,
  and report_html `layerName`/`layerType` remain
  unvalidated.

## Next (PB proposal)

Queue H seed step 21: check4 PAD_NET head-id pad-id
part `parts[3]` counted disclosure. It is the
smallest remaining substantive step: one element
(`str(parts[3])` in the same `PAD_NET` branch, same
PCB-doc + >= 4-parts gate), and the value is the
dict key deciding which PAD record a link attaches
to, so a malformed non-string element silently
coerces to a distinct pad id (`123` -> `"123"`,
potentially false-joining that PAD's geometry; no
`or ""` here, so falsy `0`/`False` become
`"0"`/`"False"`) with no disclosure. Legal strings
verbatim; non-string counted, fallback `""` (stored
under the empty key, which no PAD record matches
since empty pad ids are skipped, so the link
attaches to no pad), dynamic key
`malformed_check4_pad_net_pad_id_inputs`, same
zero-case check. Note for PB: decide and pin
whether `None` element is unset-uncounted
(proposal: yes, uniform with PA, though it
previously coerced to `"None"`), and pin the
overwrite interaction (a malformed pad-id record
stores under `""`, so unlike PA it cannot overwrite
a legal link for a real pad); head-id number part
(`parts[2]`) stays for a later step.
