# Round PV Report

Queue H step 41: check3 ATTR Footprint `value`
counted disclosure. Baseline `42b7a3b`, code
commit `f8f39f4`. No push. Pre-existing modified
reports (ROUND_EQ/ES/EX/FL/HS/IA/JE) and untracked
logs untouched; code/tests staged by filename and
staged diff verified before commit. Zero-case
captured before editing and re-verified after.

## Audit: the read site and consumption gating

One read site in scope, in `src/geotruth/check3.py`
`_load_elements` PCB ATTR branch (line 2198 at
`f795d68`, now line 2249 via `_attr_value`):

`value = str(body.get("value") or "").strip()`

It is read only when `doc_type == "PCB"`, after
`parent = str(body.get("parentId") or "")` is truthy
and the PQ-strict `key = _attr_key(body.get("key"),
stats).strip().lower()` hits one of `footprint` /
`footprintuuid` / `footprintid`. A non-empty value
is stored as `component_footprints[parent] = value`;
`_resolve_pad_link` uses it as the footprint bucket
key (the same bucket whose DOCHEAD uuid side PU just
pinned) before pad-id / pad-number resolution inside
that bucket.

Old coercion, proven synthetically before editing
on minimal boards (FOOTPRINT `fp1` pad p1 at x=0 and
`fp2` pad p1 at x=100; PCB component `c1` + ATTR
`parentId=c1`, key Footprint + `PAD_NET` NET2; pad
min x is -5 when `fp1` disambiguates, 95 when `fp2`
does, `[]` when the pad is ambiguous and dropped):

- legal `"fp1"` -> -5; legal `" fp1 "` -> -5 (strip
  preserved); legal `"fp2"` -> 95; all uncounted.
- legal `""` / whitespace `"   "` -> `[]` (no link
  stored after strip), uncounted; unique-footprint
  boards still resolved the pad globally.
- missing / `None` -> `[]`, uncounted (no link).
- truthy malformed `123` against `fp1`/`fp2` -> `[]`
  (coerced `"123"` misses); but `123` against a legal
  string uuid bucket `"123"` (plus `fp2` pad) -> -5:
  the coercion fabricated a join to a legal `"123"`
  bucket the source never wrote as a string value.
  Likewise `["fp1"]` -> `"['fp1']"` misses `fp1`, yet
  hits a legal bucket literally named `"['fp1']"`
  (-> -5): another fabricated literal join.
- falsy malformed `0` / `False` / `[]` -> `""` via
  `or`, no link stored, `[]`, uncounted.
- duplicates: `fp1` then `fp2` -> 95 (last wins);
  `fp2` then `fp1` -> -5; `fp1` then `123` -> `[]`
  (truthy malformed OVERWROTE the existing legal link
  with coerced `"123"`, dropping the pad); `fp1` then
  `0` / `False` / `[]` / `None` / `""` -> -5
  (falsy/unset skipped, existing link preserved); malformed
  under a non-footprint key or empty parent -> `[]`
  uncounted (value never read).

Fixture distribution (`tests/fixtures/pcb_wired/PCB2.epcb2`):
29 ATTR records total (16 in SYMBOL, 6 in FOOTPRINT,
7 in PCB); every `value` is a JSON string, no null
or non-string anywhere. The 7 PCB ATTR keys are
Name 1, Device 2, Designator 2, Footprint 2; the 2
Footprint values are legal strings `329beb140433107f`
and `1ce33225d401a614`, exactly the two FOOTPRINT
DOCHEAD uuids. There is no unset/malformed exporter
form in the fixture to preserve.

## Counting rule, unset semantics, fallback decision

New `_attr_value` helper mirroring the PL-PS rule
shape, with the join-bearing decisions explicit:

- Legal = string, returned verbatim; the call site's
  existing `.strip()` is unchanged (`" fp1 "` still
  links `"fp1"`). `""` and whitespace-only strings
  strip to `""`, store no link, uncounted.
- Unset: `None` and missing are the same unset,
  fallback `""`, uncounted — module-wide `None`-is-
  unset semantics (PL-PQ). Fixture justification: all
  29 ATTR values are strings, including both
  Footprint values, so there is no exporter unset
  form to preserve; `None` already collapsed to `""`
  today, so no hidden geometry change.
- Present-malformed (int incl. `0`, bool incl.
  `False`, float, list incl. `[]`/`["fp1"]`, dict):
  counted once per consumed and gated ATTR record on
  the new dynamic key
  `malformed_check3_attr_value_inputs` (nonzero only,
  surfaced through cli `check3` like the other
  `malformed_check3_*` keys), fallback `""`, never
  guessed from truthiness or coercion.
- Fallback `""` = no link stored: caller
  `if value:` skips the store, so a malformed record
  never overwrites an existing legal link and never
  coerces a key. This also changes truthy malformed
  behavior from today's silent overwrite-with-junk
  (which dropped a legal link) to preserving the
  existing link; falsy/unset already skipped and are
  unchanged.

Consumption gating, in read order:

- The ATTR branch is consumed only when `doc_type ==
  "PCB"`; ATTR records under FOOTPRINT/SYMBOL/DEVICE/
  `""` heads never read value and never count.
- Inside PCB, `parentId` truthiness gates the read,
  and the PQ-strict key must hit `footprint`/
  `footprintuuid`/`footprintid` (after strip/lower).
  A malformed value under a non-footprint key or an
  empty/missing parent is never read and must not
  count; a legal value under those gates also never
  links. A truthy non-empty parent gates the read
  even if no component with that id exists.
- A malformed `key` is already handled by PQ: it
  falls back `""`, misses the gate, and pre-empts the
  same record's value read (key counts, value does
  not). Legal keys with case/whitespace still gate.
- Duplicate ATTR records count per consumed gated
  record; linkage is last nonempty legal value wins
  (empty/missing/malformed skipped, existing link
  preserved).

## Fallback direction and spacing reasoning

Fallback `""` (no link) rather than keeping the
coerced string or inventing a sentinel:

- Unique pad ids still resolve globally via
  `_resolve_pad_link`, so the common single-footprint
  case keeps its copper; only the count is new.
- Dismantling a fabricated literal join (`value=123`
  against a legal string bucket `"123"`, or `["fp1"]`
  against `"['fp1']"`) can drop an ambiguous pad
  whose id repeats across footprints: its copper
  disappears. That is the disclosed cost of removing
  a coercion-fabricated join, the same trade-off PU
  made on the bucket side; unique pads still resolve
  globally. Keeping the coerced string preserves the
  fabrication.
- Preserving an existing link against a later
  malformed record restores copper that today's
  truthy overwrite dropped, so it can only add
  visible, dispositionable findings (the PT
  spacing-safe direction), while the counter makes
  the malformed source record visible.
- `""` also makes malformed converge with unset/
  absent, as in PL-PS/PU.

## Zero-case

Captured before editing and re-verified after,
relative paths from repo root,
`json.dumps(sort_keys=True, ensure_ascii=False)`,
no malformed key in either output — byte-identical:

- cli `check3('tests/fixtures/pcb_wired/PCB2.epcb2')`:
  369 bytes, sha256
  `18d10b72499431f68af99e110e6e4e8441abf073de4e872077c0c9acbca0de8f`.
- `check_production('tests/fixtures/production',
  'tests/fixtures/pcb_wired/PCB2.epcb2')`: 5233
  bytes, sha256
  `2e6a60f3364aa92315d9892ab55aea4cf276fde0e409c3dcc51cc0e5ab3e69a4`.

## Tests

New `test_malformed_check3_attr_value_counted_not_guessed`
in `tests/test_check3.py` (registered in the plain
runner; count 47 -> 48), pinning on the minimal
boards above: legal `fp1`/padded-with-strip `" fp1 "`/
tabbed link with existing strip, `fp2` links fp2,
all three footprint key spellings gate, all
uncounted; legal empty/whitespace no link uncounted;
missing/`None` unset with geometry identical to legal
`""` on ambiguous and unique boards, uncounted;
present-malformed `123`/`["fp1"]`/`True`/`1.5`/
`{"v": "fp1"}`/`0`/`False`/`[]`/`{}` each counted
once, fallback `""`, ambiguous drops and unique
board identical to legal, fabricated literal joins
(`123` vs legal bucket `"123"`, `["fp1"]` vs legal
bucket `"['fp1']"`) dismantled and counted while
legal string values still link; existing link
preserved against later truthy/falsy malformed
(counted, never overwritten) and against later
`None`/missing/empty/whitespace (uncounted);
duplicates count per record and last nonempty legal
value wins in both directions; gating (non-footprint
keys, empty/missing parent, non-PCB documents,
malformed key pre-emption, whitespace/case legal
key, truthy ghost parent); real-fixture mutation
(all 29 / PCB 7 / Footprint-keyed 2 ATTR values
mutated to `123`/`["fp1"]`/`0` -> exact count 2,
geometry identical to clean; `None` and `""`
uncounted; distinct malformed `101`/`102` count 2);
cli clean has no key, dirty counts 2 on the synthetic
board / 2 on both mutated fixtures, 1 on malformed
then legal, no double count despite cli's double
load.

Plain runner (`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify
PYTHONPATH=src python3 tests/xxx.py`, no pytest),
all RC=0: `test_check2.py` 27 passed,
`test_check3.py` 48 passed, `test_check4.py` 42
passed.

## Caveats

- A board whose exporter wrote a numeric/list
  Footprint value and a legal string uuid bucket
  literally equal to the coerced text (`"123"`,
  `"['fp1']"`) loses disambiguation of duplicate
  pad ids; unique pad ids still resolve globally.
  The counter names the exporter bug; the fix is
  string values at export.
- A malformed record no longer overwrites an existing
  legal link: pads that today's truthy-malformed
  overwrite dropped can reappear; that is the spacing-
  safe direction with the counter visible, but
  findings around such pads should be read with the
  counter.
- The counter does not split truthy-malformed
  (previously a named bucket or overwrite) from
  falsy-malformed (previously already `""`); the
  value's truthiness is exactly what is not trusted.
- Counting is per consumed gated ATTR record even
  when the fallback stores nothing and an existing
  link is preserved, so a duplicate malformed record
  next to a legal one counts once per record.
- Legal string values keep the existing `.strip()`
  behavior (whitespace-padded values still link);
  only non-string coercion is removed.

## Next (PW proposal)

Queue H step 42: check3 ATTR `parentId` counted
disclosure — the smallest substantive next silent-
coercion site, read in the same PCB ATTR branch
before the key gate (`src/geotruth/check3.py` line
2246 at `f8f39f4`, was 2195 at `f795d68`):
`parent = str(body.get("parentId") or "")`. It is
the other half of the ATTR linkage (`parent ->
component_footprints -> link.component_id`), so
truthy malformed `123` coerces to `"123"` (can join
a component whose id was likewise coerced by the
COMPONENT head `str(rec.head.get("id",
body.get("id", "")))` at line 2227, fabricating a
component-to-footprint link; otherwise the link is
silently never used), `["c1"]` coerces to `"['c1']"`
similarly, falsy malformed `0`/`False`/`[]` and
`null`/missing collapse to `""` and gate value off
silently. Audit needed: synthetic proof first
(legal string incl. whitespace? parentId is not
stripped today, so verbatim; missing/None; `123`
against legal component id `"123"`; `["c1"]`; `0`/
`False`), decide unset (`None`/missing -> `""`,
uncounted, PL-PQ; fixture parentId values are legal
strings), present-malformed fallback `""` counted
once with the new key, and its counting scope
because parentId is read for every PCB ATTR (7 in
the fixture, only 2 Footprint-keyed) before the key
gate — pausing the key gate would change whether a
malformed value under an empty parent is read; the
spacing direction (dismantling a fabricated parent
join can drop a linked pad's copper under duplicate
pad ids, unique pads still resolve globally; an
empty fallback gates value off so malformed values
under malformed parents stop being counted) needs
its own audit, mirroring PU/PV. Deferred: check3
COMPONENT/PAD head `id` (2227/2254), LINE/VIA/POLY
head `id` (2360/2375/2393); check2 DOCHEAD uuid via
`_as_text` and join keys; check2 `float(x/y)`
raises instead of coercing (crash-hardening, not
silent disclosure).
