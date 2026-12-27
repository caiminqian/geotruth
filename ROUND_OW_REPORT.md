# Round OW Report

Queue H seed step 16: check4 `PAD_NET` `padNet` counted
disclosure. Baseline `a4503d2`, code commit `1eb3895`. No push.
Pre-existing modified reports and untracked logs untouched;
code/test staged by name, staged diff verified before commit.

## Audit: where padNet is consumed

One store site in `src/geotruth/check4.py`, previously
`str(body.get("padNet") or "")` in the `PAD_NET` branch of
`load_pcb`. A record is consumed (stored into `pad_nets`,
keyed by head id part 3) only when `doc_type == "PCB"` and
the head id parses to >= 4 parts; parts 1/2 supply the
component id and pad number. Non-PCB documents, short /
missing / malformed head ids, and records before any PCB
`DOCHEAD` never read `padNet`. Duplicate links for the same
pad overwrite the stored tuple (last write wins), but each
consumed record was read, so each counts. A consumed record
whose pad/component never joins is still stored and read,
so it counts too.

The stored value becomes `PadSource.net` when the pad joins
its component. Downstream in check4 it is the pad's net
label for finding attribution: `GERBER_PAD_MISSING` and
`GERBER_PAD_SIZE_MISMATCH` carry `net=pad.net or None` and
`detail["net"]`. Legal values are JSON strings (fixture:
4/4 strings, GND/VCC/$1N1 x2, 4 pads); no non-string
`padNet` exists in the fixture. check2/check3/inject read
`padNet` independently and are out of scope.

## Evidence (before fix)

Synthetic minimal board (PCB `DOCHEAD`, COMPONENT, ATTR
Designator R1, PAD, PAD_NET) through `load_pcb`:

- `padNet` = `123`/`True`/`1.5`/`["GND"]`/`{"x": 1}` each
  silently `str()`-coerced to a distinct net label (`'123'`,
  `'True'`, `'1.5'`, `"['GND']"`, `"{'x': 1}"`) on pad R1/1
  with no count anywhere — `PcbModel` had no padNet counter
  and `coverage` had no such key.
- Falsy `0`/`False`/`[]` silently became `""`, identical to
  legal unset, also undisclosed.
- `None`, missing, and `""` all stored `""` (the `or ""`
  already erased any distinction).
- Non-PCB doc and short head id: record unconsumed, no pad.

## Fix

`src/geotruth/check4.py` only (cli `check4` delegates to
`check_production`, so the coverage key flows through
unchanged), mirroring the Round OS `netName` pattern:

- New `_pad_net` helper: legal = string, returned verbatim;
  `None`/missing = unset, uncounted; any other non-string
  value (number, bool, list, dict, NaN, including falsy
  `0`/`False`/`[]`) increments
  `malformed_check4_pad_net_inputs` and falls back to `""`.
- `None`/missing reasoning: same convention as prior
  `malformed_*_inputs` rounds, and here semantics prove
  nothing otherwise — the old `str(... or "")` mapped
  `None`, missing, and `""` to the identical stored `""`,
  so there is no distinguishable state to disclose
  separately.
- Key `malformed_check4_pad_net_inputs` (matches existing
  `malformed_check4_*` convention), carried on `PcbModel`,
  emitted in `check_production` result `coverage` only when
  nonzero, following Round OV surfacing.
- Counting semantics: once per consumed `PAD_NET` record
  (single `load_pcb` pass, no double-load/double-count
  path). Consumed means `doc_type == "PCB"` and head id
  >= 4 parts; unconsumed records are uncounted. Duplicate
  links each count even though the last write wins, and
  consumed-but-unlinked records count — the record was
  read and stored either way, same as OV.
- Disclosure only for legal inputs (byte-identical, zero
  case); a malformed net label becomes `""` (unset)
  instead of a distinct coerced label, counted, not
  guessed back.

## Pin test

`test_malformed_check4_pad_net_counted_not_guessed` in
`tests/test_check4.py` (runner count 32 -> 33):

- Base count 0 (4 `PAD_NET` records, all strings, 4 pads
  D1/1 $1N1, D1/2 GND, R1/1 VCC, R1/2 $1N1).
- Legal strings verbatim, uncounted: GND, VCC, $1N1,
  NET-1, custom name, `""`.
- `None`/missing/`""`: uncounted, stored `""`, pad nets
  identical across the three (unset reference).
- GND record malformed (123/True/1.5/`["GND"]`/`{"x": 1}`/
  NaN/0/False/`[]`): count 1 each, all pad nets identical
  to the unset reference.
- All 4 `PAD_NET` records malformed: count 4 (per consumed
  record), all pad nets `""`.
- Synthetic linked pad: legal GND uncounted; unset trio
  uncounted `""`; malformed 123/`["GND"]`/True/0/False/`[]`
  count 1, net `""`.
- Unconsumed uncounted: non-PCB doc; head id < 4 parts,
  missing, or malformed; record before any PCB `DOCHEAD`.
- Consumed but unlinked (no PAD/component): count 1.
- Duplicate pad link both orders: count 1, last write wins.
- Coverage key absent on clean input, 1 on GND mutation,
  cli delegates with same count.

## Zero case (legal inputs unchanged)

`check_production(tests/fixtures/production, PCB2.epcb2)`
with relative paths, `json.dumps(..., sort_keys=True,
ensure_ascii=False)`: 5233 bytes, sha256
`2e6a60f3364aa92315d9892ab55aea4cf276fde0e409c3dcc51cc0e5ab3e69a4`,
verified before editing and byte-identical after the fix;
coverage has no `malformed_check4_pad_net_inputs` key
(and no other malformed key).

## Tests

- `tests/test_check4.py`: 33 passed.
- `tests/test_check3.py`: 35 passed.
- `tests/test_check3_dedup.py`: 12 passed.

## Caveats

- Malformed padNet behavior changes by design from a
  distinct coerced label to `""` (unset); the only other
  change is disclosure. A malformed `padNet` still loses
  the pad's net attribution — counted, not guessed back.
- ATTR `key`/`parentId`/`value`, PAD `num`, and head/body
  `id` fields in check4 remain `str()`-coerced; check2/
  check3/inject `padNet`, check3 `plated=bool(...)`/
  `netName`/`docType`/`layerType`, and report_html
  `layerName`/`layerType` remain unvalidated.

## Next (OX proposal)

Queue H seed step 17: check4 ATTR Designator `value`
counted disclosure. It is the smallest remaining
substantive step: one store site
(`designator_attrs.setdefault(parent, str(body.get("value")
or ""))`, consumed only when `parentId` is non-empty and
`key == "Designator"`; fixture 29/29 ATTR records all
string key/parentId/value, 6 Designator values), and the
stored value is the component designator joining BOM/PnP
reconciliation and pad attribution, so a malformed
non-string silently becomes a distinct designator (falsy
values silently empty, which then drops the component
from the model entirely via the `if not designator`
gate) with no disclosure. Legal strings verbatim;
`None`/missing uncounted per convention (old `or ""`
already maps both to `""`); non-string counted, fallback
`""`, dynamic key
`malformed_check4_designator_value_inputs`, same zero-case
check. Note for OX: `setdefault` means the first
Designator record per parent wins — decide and pin whether
a superseded duplicate counts (read-but-discarded) and
that fallback `""` drops the component, a behavior change
beyond disclosure for truthy malformed values.
