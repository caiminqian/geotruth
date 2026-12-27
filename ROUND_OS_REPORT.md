# Round OS Report

Queue H seed step 12: check4 `netName` counted disclosure.
Baseline `69c7fdf`, code commit `1b3b72b`. No push. Pre-existing
modified reports and untracked logs untouched; code/test staged
by name, staged diff verified before commit.

## Audit: where netName is consumed

Two read sites in `src/geotruth/check4.py`, both previously
`str(body.get("netName") or "")`:

- LINE (PCB): stored as `TrackSource.net`. Not an entry gate:
  entry is gated by key presence (`layerId` + 4 endpoints);
  `netName` key itself is not required. Downstream `line.net`
  is only a label in `GERBER_TRACK_MISSING` finding text/detail
  (`net=line.net or None`); matching is geometric, never by net.
  Fixture: 7 LINEs, nets VCC/$1N1/GND (all strings).
- POUR/FILL/POLY (PCB candidates): stored as `PourSource.net`,
  read only in the branch where `layerId is not None` and
  `path` is present; otherwise the candidate tuple carries `""`
  and `netName` is not consumed. Not an entry gate: candidate
  entry depends on `layerId`/`path` presence and later layer/
  ring resolution; `pour.net` is never read downstream (stored
  label only). Fixture has no PCB pour records (pours=0);
  probes use synthetic PCB POUR/FILL/POLY.
- Not consumed: non-PCB LINE/POUR/FILL/POLY, LINE tombstones
  (missing `layerId`/endpoint key, dropped before `netName`
  is read). `PAD_NET` body `padNet` is a different field and
  remains `str()`-coerced (out of scope, see Caveats).
- Legal values are JSON strings, including `""` (unnamed net);
  no non-string `netName` exists in the fixture corpus.

## Evidence (before fix)

Fixture `tests/fixtures/pcb_wired/PCB2.epcb2`, synthetic
mutations through `load_pcb`:

- LINE `123`/`True`/`1.5`/`["GND"]`/`{"x": 1}`/NaN silently
  became distinct net labels `'123'`/`'True'`/`'1.5'`/
  `"['GND']"`/`"{'x': 1}"`/`'nan'` (all 7 still enter);
  falsy `0`/`False`/`[]` silently became `""`; missing/`None`/
  `""` became `""`; `"GND"` unchanged.
- Synthetic PCB POUR/FILL/POLY (each kind): `123`/`True`/
  `["GND"]` entered pours labelled `'123'`/`'True'`/
  `"['GND']"`; `0` became `""`; missing became `""`;
  `layerId=None`, missing `path`, or non-PCB doc meant the
  value was never read.
- No count anywhere: `PcbModel` had no netName counter and
  `coverage` had no such key.

## Fix

`src/geotruth/check4.py` only (cli `check4` delegates to
`check_production`, so the coverage key flows through unchanged):

- New `_net_name` helper: legal = string, returned verbatim
  (including `""`); `None`/missing = unset, uncounted (same
  convention as prior `malformed_*_inputs` rounds; nothing in
  the semantics distinguishes missing from explicit `None`,
  both already meant unnamed net); any other non-string value
  (number, bool, list, dict, NaN, including falsy `0`/`False`/
  `[]`) increments `malformed_check4_net_name_inputs` and
  falls back to `""`, the existing unset default at both sites.
- Key `malformed_check4_net_name_inputs` (matches existing
  `malformed_check4_*` convention).
- Count carried on `PcbModel`, emitted in `check_production`
  result `coverage` only when nonzero, following
  `malformed_check4_layer_id_inputs` surfacing (Round OR).
- Counting semantics: only records where `netName` is actually
  consumed, once per record (single `load_pcb` pass, no
  double-load/double-count path): LINE only after the
  key-presence entry gate (tombstones uncounted; `netName` is
  not a value gate so no dropped-record exception); PCB
  POUR/FILL/POLY only when `layerId is not None` and `path`
  present. Malformed values never drop a record: LINE still
  enters, pour candidate still enters pours with net `""`.

## Pin test

`test_malformed_check4_net_name_counted_not_guessed` in
`tests/test_check4.py` (runner count 28 -> 29):

- LINE: base count 0, nets {VCC, $1N1, GND}; all-7 malformed
  (123/True/1.5/["GND"]/{"x": 1}/NaN/0/False/[]) counts 7 with
  `lines` identical to legal unset; `None`/missing/`""`
  uncounted, `"GND"` verbatim; tombstone (missing `startX`,
  malformed netName) drops all records, uncounted.
- Synthetic POUR/FILL/POLY (each kind): legal `"GND"` verbatim;
  `None`/missing uncounted `""`; malformed (123/True/["GND"]/
  0/False) counts 1, pours identical to unset; `layerId=None`,
  missing `path`, and non-PCB doc each uncounted.
- Coverage key absent on clean input, 7 on all-LINE mutation,
  cli delegates with same count.

## Zero case (legal inputs unchanged)

`check_production(tests/fixtures/production, PCB2.epcb2)` with
relative paths, `json.dumps(..., sort_keys=True,
ensure_ascii=False)`: 5233 bytes, sha256
`2e6a60f3364aa92315d9892ab55aea4cf276fde0e409c3dcc51cc0e5ab3e69a4`,
verified before editing and byte-identical after the fix;
coverage has no `malformed_check4_net_name_inputs` key.

## Tests

- `tests/test_check4.py`: 29 passed.
- `tests/test_check3.py`: 35 passed.
- `tests/test_check3_dedup.py`: 12 passed.

## Caveats

- Malformed netName behavior changes by design: bad values no
  longer invent distinct net labels (or silently vanish when
  falsy); they fall back to unnamed `""` and are disclosed.
  Legal inputs are byte-identical (zero case).
- `PAD_NET` `padNet`, LAYER `layerType`/`layerName`, ATTR
  `key`/`parentId`/`value`, PAD `num`, head/body `id` fields,
  and DOCHEAD `docType` in check4 remain `str()`-coerced;
  check3 `plated=bool(...)`/`netName`/`docType` remain
  unvalidated.
- A pour candidate whose ring/layer later fails resolution
  still counts its malformed netName (value was consumed at
  candidate intake, same as Round OR layerId semantics).

## Next (OT proposal)

Queue H seed step 13: check4 DOCHEAD `docType` counted
disclosure. It is the smallest remaining substantive step:
one read site (`str(body.get("docType", ""))`), but unlike the
label-only fields above it is a value gate for the whole
document (`doc_type == "PCB"` admits LINE/VIA/PAD_NET/
POUR/FILL/POLY/COMPONENT records), so a malformed non-string
silently disables every PCB record in that document with no
disclosure. Legal strings verbatim; `None`/missing uncounted
per convention; non-string counted, fallback `""` (gating
unchanged: no non-string JSON value `str()`-coerces to
`"PCB"`, so behavior is identical, only disclosed). Audit
multi-DOCHEAD files (PCB + FOOTPRINT docs) for per-record
counting, same zero-case check. check3 `docType` stays a
separate later step.
