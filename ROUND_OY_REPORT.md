# Round OY Report

Queue H seed step 18: check4 PAD `num` counted
disclosure. Baseline `cf2718f`, code commit `e9696cd`.
No push. Pre-existing modified reports and untracked
logs untouched; code/test staged by name, staged diff
verified before commit.

## Audit: where PAD num is consumed

One store site in `src/geotruth/check4.py`, previously
`"number": str(body.get("num", ""))` in the `PAD` branch
of `load_pcb`. A record is consumed only when the pad id
(`str(head.get("id", body.get("id", "")))`) is non-empty;
an empty head id does not fall back to the body id, a
missing head id does. Unlike `PAD_NET`/`COMPONENT`, `PAD`
has no doc gate: records under a non-PCB doc or before
any `DOCHEAD` are stored and join a later PCB component
(verified synthetically). `pads_raw[pad_id]` overwrite
means the last record per pad id wins; earlier duplicates
are read but discarded. A consumed record whose pad never
links (no `PAD_NET`, or the linked component never joins)
is still stored and read.

The stored value is only the fallback pad number:
`PadSource.number = link_number or str(raw["number"])`,
where `link_number` is `str(parts[2])` from the `PAD_NET`
head id. So `num` decides pad attribution in findings
only when the link number is empty; with a non-empty link
number it is inert (but still read). Legal values are
JSON strings (fixture: 4/4 PAD `num` strings `"1"`/`"2"`,
and every fixture link number is non-empty, so the
fallback never surfaces there). check2/check3 read `num`
independently and are out of scope.

`None` adjudication: unset, uncounted. Unlike the
`or ""` fields, missing defaulted to `""` but `None`
coerced to `"None"` — a distinguishable state. It still
counts as unset, not malformed, because (a) every prior
`malformed_*_inputs` round treats `None` as unset, and
breaking that uniformity for one field would make counts
incomparable; (b) `null` is this format's unset marker
(PAD `hole`/`connectMode`/`spokeSpace` are routinely
null), so a null `num` most plausibly means "no number",
same as missing/`""`; (c) `"None"` is a `str()` artifact,
not a pad number anyone set. Fallback `""` therefore
makes `None`/missing/`""` identical; the only behavior
change is the `"None"` artifact disappearing, pinned in
the test.

## Evidence (before fix)

Synthetic minimal board (PCB `DOCHEAD`, COMPONENT, ATTR
Designator, PAD, PAD_NET with empty link number) through
`load_pcb`:

- `num` = `123`/`True`/`1.5`/`["1"]`/`{"x": 1}` each
  silently `str()`-coerced to a distinct pad number
  (`'123'`, `'True'`, `'1.5'`, `"['1']"`, `"{'x': 1}"`),
  with no count anywhere — `PcbModel` had no pad-num
  counter and `coverage` had no such key.
- Falsy `0`/`False`/`[]` became `'0'`/`'False'`/`'[]'`
  (no `or ""` erasure at this site), also undisclosed.
- `None` became `'None'`; missing and `""` became `""`.
- Link number `"7"` won over both legal `"9"` and
  malformed `123` fallback; the malformed value was
  still read with no disclosure.
- Duplicates: last wins (`123` then `"9"` -> `"9"`;
  `"9"` then `123` -> `'123'`).
- Unconsumed: empty head id stored nothing. PAD under
  FOOTPRINT or before `DOCHEAD` was stored and joined a
  later PCB component (pre-`DOCHEAD` verified directly).

## Fix

`src/geotruth/check4.py` only (cli `check4` delegates to
`check_production`, so the coverage key flows through
unchanged), mirroring the Round OX designator pattern:

- New `_pad_num` helper: legal = string, returned
  verbatim; `None`/missing = unset, uncounted (see
  adjudication above); any other non-string value
  (number, bool, list, dict, NaN, including falsy
  `0`/`False`/`[]`) increments
  `malformed_check4_pad_num_inputs` and falls back to
  `""`.
- Key `malformed_check4_pad_num_inputs` (matches
  existing `malformed_check4_*` convention), carried on
  `PcbModel`, emitted in `check_production` result
  `coverage` only when nonzero, following Round OX
  surfacing.
- Counting semantics: once per consumed PAD record
  (single `load_pcb` pass, no double-load/double-count
  path). Consumed means non-empty pad id, in any doc
  (no doc gate); unconsumed records are uncounted. A
  superseded duplicate counts — it was read before the
  overwrite discarded it, same read-but-discarded rule
  as OW/OX — and consumed-but-unlinked records count.
  A non-empty link number makes the fallback inert but
  does not un-consume the record, so it still counts.
- Behavior change beyond disclosure, by design: a
  malformed `num` now falls back to `""` instead of a
  distinct coerced pad number, visible only when the
  link number is also empty; `None` loses its `"None"`
  artifact the same way. Counted, not guessed back.
- Legal inputs byte-identical (zero case below).

## Pin test

`test_malformed_check4_pad_num_counted_not_guessed`
in `tests/test_check4.py` (runner count 34 -> 35):

- Base count 0 (4 PAD, all string `num`; pads
  D1/R1 x `1`/`2` from link numbers).
- Fixture mutation: one malformed `num` counts 1, pad
  numbers unchanged (link wins); legal/unset values
  uncounted; all 4 malformed counts 4.
- Synthetic empty-link board: legal strings verbatim
  (`1`, `A1`, custom), uncounted; `None`/missing/`""`
  uncounted, identical pad-present number-`""` state
  (unset reference, `None` adjudication pinned).
- Malformed (123/True/1.5/`["1"]`/`{"x": 1}`/NaN/0/
  False/`[]`): count 1 each, state identical to unset.
- Non-empty link number: wins over legal and malformed
  fallback; malformed still counts 1.
- Duplicates/overwrite: last wins; `123`+`"9"` count
  1 number `9` (superseded duplicate counts); `"9"`+
  `123` count 1 number `""`; `123`+`456` count 2.
- Unconsumed uncounted: empty head id (body id not
  consulted), no id anywhere; body-id fallback is
  consumed and counts.
- Consumed but unlinked (no `PAD_NET`; link to ghost
  component): count 1.
- No doc gate: FOOTPRINT-doc and pre-`DOCHEAD` PAD
  records consumed — legal joins later PCB component,
  malformed counts 1 with number `""`.
- Coverage key absent on clean input, 1 on fixture
  mutation, cli delegates with same count.

## Zero case (legal inputs unchanged)

`check_production(tests/fixtures/production, PCB2.epcb2)`
with relative paths, `json.dumps(..., sort_keys=True,
ensure_ascii=False)`: 5233 bytes, sha256
`2e6a60f3364aa92315d9892ab55aea4cf276fde0e409c3dcc51cc0e5ab3e69a4`,
verified before editing and byte-identical after the fix;
coverage has no `malformed_check4_pad_num_inputs`
key (and no other malformed key).

## Tests

- `tests/test_check4.py`: 35 passed.
- `tests/test_check3.py`: 35 passed.
- `tests/test_check3_dedup.py`: 12 passed.

## Caveats

- Malformed `num` behavior changes by design from a
  distinct coerced pad number to `""`, and `None` from
  `"None"` to `""`; both visible only when the PAD_NET
  link number is empty. The only other change is
  disclosure. A malformed fallback still loses pad
  attribution in that case — counted, not guessed back.
- ATTR `key`/`parentId`, PAD_NET head-id parts
  (component/number/pad id), and head/body `id` fields
  in check4 remain `str()`-coerced; check2/check3 `num`,
  check1/check2/inject Designator, check3
  `plated=bool(...)`/`netName`/`docType`/`layerType`,
  and report_html `layerName`/`layerType` remain
  unvalidated.

## Next (OZ proposal)

Queue H seed step 19: check4 ATTR `parentId` counted
disclosure. It is the smallest remaining substantive
step: one read site (`str(body.get("parentId") or "")`
in the `ATTR` branch, consumed only when `key` equals
`"Designator"`), and the value is the join key deciding
which component a Designator attaches to, so a malformed
non-string silently coerces to a distinct parent
(`123` -> `"123"`, potentially false-joining a component
with that id; falsy values silently drop the record)
with no disclosure. Legal strings verbatim; non-string
counted, fallback `""` (record unconsumed, same as
falsy today), dynamic key
`malformed_check4_attr_parent_id_inputs`, same zero-case
check. Note for OZ: `key` itself is a pure gate
(non-string never equals `"Designator"`, classification
unchanged like docType), so `parentId` is the
substantive half; decide and pin whether a malformed
parentId on a non-Designator record counts (proposal:
no — never read for joining).
