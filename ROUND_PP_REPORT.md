# Round PP Report

Queue H step 35: check3 PAD `defaultPad.padType`
shape counted disclosure. Baseline `c390f82`, code
commit `91b7b6a`. No push. Pre-existing modified
reports (ROUND_EQ/ES/EX/FL/HS/IA/JE) and untracked
logs untouched; code/tests staged by filename and
staged diff verified before commit. (Hand-finished
after the dispatched worker died silently with no
edits/commits; HEAD was verified unmoved at `c390f82`
before editing, and the zero-case was captured before
editing.)

## Audit: the read site and consumption gating

One read site in `src/geotruth/check3.py`
`_load_elements` PAD branch (line 2092 at baseline):
`shape=str(default_pad.get("padType", ""))`, stored
as `_PadDef.shape`. Two consumers upper-compare it
against `RECT`/`ELLIPSE`/`ROUND`: `_pad_is_copper_free`
(copper-free hole test) and `_pad_element` (rectangle
Polygon vs circle vs the conservative no-guess
outline, where a non-special shape builds no pad
element at all).

Proven synthetically before fixing (FOOTPRINT PAD
linked from a PCB component, varying `padType`):
legal `"RECT"`/`"rect"` -> Polygon; `"ELLIPSE"`/
`"ROUND"` (incl. lowercase) -> Circle; legal
`"NGON"`/`" RECT"`/`""` and unset `None`/missing ->
no pad element; malformed `123`/`0`/`True`/`False`/
`1.5`/`["RECT"]`/`[]`/`{"t": "RECT"}` -> exactly the
no-element outcome, with no counter in any case.
This site has no `or`, so explicit `null` coerced to
`"None"` (not `""`), `123` to `"123"`, `["RECT"]` to
`"['RECT']"` — the pad silently lost its declared
outline class. No JSON non-string coerces (after
`upper()`) to `RECT`/`ELLIPSE`/`ROUND`, so malformed
can only subtract the outline class, never fabricate
one; dirty-case geometry is therefore unchanged by
the fix — disclosure only. Rounds PL (`_pad_net_net`),
PM (`_net_name`), PN (`_layer_type`) and PO
(`_doc_type`) are the direct precedents and their
semantics are mirrored.

Fixture verified: 4 PAD records, all
`padType="RECT"`, all legal strings.

Consumption gating, in read order:

- An empty primitive-id PAD record is skipped
  (`continue`) before `defaultPad` is even read, so
  its `padType` is never consumed and never counts.
- A non-dict `defaultPad` (`"RECT"`, `123`, `None`,
  `["RECT"]`, missing) is replaced by `{}` before the
  read, so its `padType` is never read and never
  counts (width/height likewise fall back unset).
- PAD records are consumed in every doc type: the
  branch runs before the `doc_type != "PCB"` gate and
  bucket choice (FOOTPRINT `doc_uuid` bucket vs
  anonymous) does not gate the read, so FOOTPRINT and
  anonymous pads count alike. Pinned under FOOTPRINT/
  SYMBOL/PCB/`""` doc heads (legal RECT resolves via
  the anonymous bucket with identical geometry).
- Duplicates count per consumed record; same-id
  overwrite does not undo consumption (malformed then
  legal RECT: count 1, element built; malformed then
  malformed: count 2, no element).

## Counting rule implemented

New helper `_pad_type(value, stats)` in check3, used
by the one read site, following the established
`malformed_*_inputs` pattern:

- Legal = string, returned verbatim (no strip;
  existing upper-compare unchanged, so `"rect"` is
  still a rectangle and `" RECT"` still non-special,
  as today).
- `None`/missing = unset, fallback `""` (non-special
  outline), uncounted. Note today's `"None"` coercion
  was equally non-special, so geometry is unchanged —
  pinned against the `""` geometry signature.
- Present-malformed (int incl. `0`, bool incl.
  `False`/`True`, float, list incl. `[]`, dict) =
  counted once per consumed PAD record on the dynamic
  key `malformed_check3_pad_type_inputs`, fallback
  `""`, never guessed. Because no malformed value
  could ever coerce into `RECT`/`ELLIPSE`/`ROUND`, the
  fallback preserves dirty-case geometry bit for bit.
- Surfaced via cli `check3` dynamic keys (added to
  both the stats seed and
  `_add_malformed_transform_keys`), nonzero only.
  Cli loads the file twice but passes stats once (to
  `check_spacing`), so no double count; pinned by
  test.

## Zero-case

Captured before editing and re-verified after:
cli `check3('tests/fixtures/pcb_wired/PCB2.epcb2')`
`json.dumps(sort_keys=True, ensure_ascii=False)` is
369 bytes, sha256
`18d10b72499431f68af99e110e6e4e8441abf073de4e872077c0c9acbca0de8f`,
no malformed key — byte-identical.

## Tests

New `test_malformed_check3_pad_type_counted_not_guessed`
in `tests/test_check3.py` (registered in the plain
runner; count 43 -> 44), pinning: legal
`RECT`/`rect`/`Rect` -> Polygon and
`ELLIPSE`/`ellipse`/`ROUND`/`round` -> Circle,
uncounted; other legal strings `NGON`/`" RECT"`/
`"RECT "`/`SLOT`/`""` verbatim non-special (no pad
element), uncounted; `None`/missing unset uncounted
with geometry identical to `""`; present-malformed
`123/0/True/False/1.5/["RECT"]/[]/{"t": "RECT"}` each
counted once, geometry identical to the legal `""`
case; duplicates count per record (malformed+legal
RECT: count 1, Polygon built; malformed+malformed:
count 2); empty primitive-id skip and non-dict
`defaultPad` (`"RECT"`/`123`/`None`/`["RECT"]`)
pre-emption, neither counts; PAD consumption across
FOOTPRINT/SYMBOL/PCB/`""` doc heads (legal RECT
geometry identical, malformed counted once in each);
real-fixture mutation (all 4 PAD `padType` = `123`
-> count 4, geometry identical to the `padType=""`
fallback mutation and to the `None` mutation, None
uncounted); cli clean has no key, dirty counts 2
(synthetic) / 4 (fixture) with no double count from
the double load.

Plain runner (`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify
PYTHONPATH=src python3 tests/xxx.py`, no pytest),
all RC=0: `test_check3.py` 44 passed,
`test_check2.py` 25 passed, `test_check4.py` 42
passed.

## Caveats

- Disclosure only: a board whose exporter wrote
  numeric `padType` values still loses those pads'
  outline class (no pad element built, copper-free
  hole test conservative), now counted instead of
  silent. Guessing an outline from a malformed value
  would risk fabricating copper geometry.
- The counter does not split by which outline class
  was lost; the malformed value itself carries no
  reliable shape signal.
- `report_html` runs check3 internally without
  surfacing malformed stats; unchanged, same as all
  prior check3 `malformed_*` keys.
- Remaining `str(... or "")` / silent-coercion sites
  in the check3/check2 loaders (grep after this
  round, line numbers at `91b7b6a`): check3 DOCHEAD
  `uuid` (2050), COMPONENT head `id` (2053), ATTR
  `parentId`/`key`/`value` (2072-2075), PAD
  primitive-id (2080), element primitive-id
  `str(rec.head.get("id", ""))` (2186/2201/2219);
  check2 ATTR `key` (312), `partId` (326/332 no-`or`,
  370), head `id` (331/338), component/pad `id`
  (455/459). The detail-dict sites (check3 ~510-860)
  read internally generated findings, not source
  records, and are not disclosure candidates.

## Next (PQ proposal)

Queue H step 36: check3 ATTR `key` counted
disclosure — the smallest substantive remaining
site (`src/geotruth/check3.py` line 2073 at this
baseline, `key=str(body.get("key") or
"").strip().lower()`). The ATTR branch (PCB docs
only) compares `key` against `footprint`/
`footprintuuid`/`footprintid` to record the
component -> footprint-document linkage in
`component_footprints`; a malformed truthy key
coerces silently (`123` -> `"123"`, `["Footprint"]`
-> `"['footprint']"` after strip/lower) and never
matches, so the linkage is silently dropped and the
component's pads fall back to anonymous/global-unique
resolution, uncounted. No JSON non-string coerces
(after `strip().lower()`) into the three footprint
names, so malformed can only subtract the linkage,
never fabricate one — disclosure-only, dirty
geometry unchanged, exactly mirroring PN/PO/PP.
Apply the PL/PM/PN/PO/PP rule: legal = string
verbatim (existing strip/lower compare unchanged);
missing/`None` unset uncounted (fallback `""` as
today); present-malformed (incl. falsy `0`/`False`/
`[]`, which today's `or` also maps to `""`) counted
once per consumed ATTR record on dynamic key
`malformed_check3_attr_key_inputs` only when nonzero,
fallback `""`. Pin gating: ATTR records are consumed
only in PCB docs (a malformed key in a
FOOTPRINT/SYMBOL doc never counts); `parentId` is
read before `key` but does not gate the key read,
while `value` is read only when parent and key match,
so a malformed key pre-empts the value read on the
same record; duplicate ATTR records count per
consumed record, linkage last-wins. Zero-case
byte-identical check against the check3 fixture
output (369 bytes, sha256 above). Alternatives
considered and deferred: DOCHEAD `uuid` (2050) and
ATTR `value` (2075) are join keys — malformed `123`
-> `"123"` can false-join today, so a strict `""`
fallback changes join semantics and needs its own
audit, like ATTR `parentId` and COMPONENT/PAD head
`id`; element primitive-id (2186/2201/2219) is
label-only in findings detail — smaller but not
substantive; check2 `partId` coerces consistently
across its read sites today, so a strict fallback
risks false-joining distinct parts on `""` — a
bigger design question than one disclosure round.
