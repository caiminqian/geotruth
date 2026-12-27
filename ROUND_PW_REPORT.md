# Round PW Report

Queue H step 42: check3 ATTR `parentId`
counted disclosure. Baseline `d0c54bb`, code
commit `948bddd`. No push. Pre-existing modified
reports (ROUND_EQ/ES/EX/FL/HS/IA/JE) and untracked
logs untouched; code/tests staged by filename and
staged diff verified before commit. Zero-case
captured before editing and re-verified after.

## Audit: the read site and both halves of the join

One read site in scope, in `src/geotruth/check3.py`
`_load_elements` PCB ATTR branch (line 2246 at
`f8f39f4`):

`parent = str(body.get("parentId") or "")`

It is read for every PCB ATTR immediately before
`key = _attr_key(body.get("key"), stats).strip().lower()`,
and only then gated by
`if parent and key in ("footprint", "footprintuuid",
"footprintid")`. The gated body reads
`value = _attr_value(...).strip()` (PV), stores
`component_footprints[parent] = value`, and later
PAD_NET resolves `footprint_id =
component_footprints.get(component_id)` before
`_resolve_pad_link`. `parent` is therefore the
component-id half of the join whose footprint-uuid
half PU/PV just pinned.

Old coercion, proven synthetically before editing on
minimal boards (two FOOTPRINT docs `fp1` pad p1 at
x=0 and `fp2` pad p1 at x=100, PCB component plus
ATTR Footprint `fp1` plus PAD_NET to p1; min_x is -5
when `fp1` resolves, `[]` when the duplicate pad id is
ambiguous and dropped, and the single-bucket board
still resolves the pad globally to -5):

- legal `"c1"` -> -5; legal `"123"` against a
  component whose legal string id is `"123"` -> -5;
  both uncounted.
- legal `" c1 "` -> `[]` (no strip today; it only
  links a component literally named `" c1 "`), uncounted.
- missing / `None` -> `[]`, uncounted.
- truthy malformed `123` against legal string
  component id `"123"` -> -5: the coercion fabricated
  a component-to-footprint join the source never wrote
  as a string. `123` against `c1` -> `[]` (coerced
  `"123"` misses; link silently never used).
  `["c1"]` -> `"['c1']"` misses `c1`, yet joins a
  legal component literally named `"['c1']"` -> -5
  (another fabricated literal join).
- falsy malformed `0` / `False` / `[]` -> `""` via
  `or`, gate off, `[]`, uncounted; distinguishable
  from `None`/missing only by nothing at all.

Fixture distribution (`tests/fixtures/pcb_wired/PCB2.epcb2`):
29 ATTR records total; the 7 in the PCB doc have
parentId `8052bcab54d49116` (Name/Device/Designator/
Footprint) and `da46aaf6401a214b` (Footprint/
Designator/Device), every one a legal JSON string.
Only the 2 Footprint-keyed records gate the value
read today. There is no unset or malformed exporter
form in the fixture to preserve.

## Counting rule, unset semantics, fallback decision

New `_attr_parent_id` helper mirroring PL-PV, with
the join-bearing decisions explicit:

- Legal = string returned verbatim, no strip added
  (`" c1 "` stays `" c1 "`, matching today). `""` is a
  legal empty string: returns `""`, gates value off,
  uncounted.
- Unset: `None` and missing are the same unset,
  fallback `""`, uncounted (module-wide `None`-is-
  unset semantics, PL-PQ; fixture parentIds are all
  legal strings; `None` already collapsed to `""`
  today, so no hidden geometry change).
- Present-malformed (int incl. `0`, bool incl.
  `False`, float, list incl. `[]`/`["c1"]`, dict):
  counted once per consumed PCB ATTR record on the new
  dynamic key `malformed_check3_attr_parent_id_inputs`
  (nonzero only, surfaced through cli `check3` like
  the other `malformed_check3_*` keys), fallback `""`,
  never guessed from truthiness or coercion.

Counting scope (decided and justified): parentId is
read for every PCB ATTR before the key gate, so a
malformed parentId under a non-footprint key, an empty
key, or a malformed key IS counted — the read already
happened and its value was already distrusted; pausing
the count on the key would hide an exporter bug on a
record the reader did consume. Non-PCB ATTR documents
(FOOTPRINT/SYMBOL/DEVICE/empty/unknown) never read
parentId and never count. The fallback `""` makes
`if parent and ...` false, so a malformed/empty parent
closes the value gate: a malformed value on the same
record stops being read and is not counted (the
untrusted parent pre-empts it), while a legal value on
that record stores nothing. A malformed key still
counts even when parent is malformed/empty, because
key is read unconditionally after parent. Duplicate
ATTR records count per consumed record.

## Spacing direction and fallback reasoning

Fallback `""` (no parent, no link stored) rather than
keeping the coerced string or inventing a sentinel:

- Dismantling a fabricated literal join (`parentId=123`
  against legal string component id `"123"`, or
  `["c1"]` against literal `"['c1']"`) can drop that
  component's linked pad copper when its pad id repeats
  across footprint buckets, because the bucket lookup is
  no longer disambiguated. That is the disclosed cost of
  removing a coercion-fabricated join (same trade-off as
  PU/PV on the bucket/value side); unique pad ids still
  resolve globally via `_resolve_pad_link`, so geometry
  is unchanged there.
- An empty fallback gates value off, so a malformed
  parent cannot coerce or store a junk link, and never
  overwrites an existing legal link from an earlier
  record; malformed-then-legal and legal-then-malformed
  both retain the legal link. Restoring copper that
  today's truthy-malformed overwrite could drop is the
  PT spacing-safe direction, with the counter visible.
- Malformed converges with unset/absent as in PL-PS/PU/PV;
  the counter names the exporter bug instead of guessing.

## Zero-case

Captured before editing and re-verified after, relative
paths from repo root,
`json.dumps(sort_keys=True, ensure_ascii=False)`, no
malformed key in either output — byte-identical:

- cli `check3('tests/fixtures/pcb_wired/PCB2.epcb2')`:
  369 bytes, sha256
  `18d10b72499431f68af99e110e6e4e8441abf073de4e872077c0c9acbca0de8f`.
- `check_production('tests/fixtures/production',
  'tests/fixtures/pcb_wired/PCB2.epcb2')`: 5233 bytes,
  sha256
  `2e6a60f3364aa92315d9892ab55aea4cf276fde0e409c3dcc51cc0e5ab3e69a4`.

## Tests

New `test_malformed_check3_attr_parent_id_counted_not_guessed`
in `tests/test_check3.py` (registered in the plain
runner; count 48 -> 49), pinning on the minimal boards
above: legal `"c1"`/`"123"` link verbatim uncounted;
whitespace-padded `" c1 "` misses `"c1"` and links only
a literal spaced component id, no strip added; legal
`""` gates off uncounted; missing/`None` unset with
geometry identical to legal `""` on ambiguous and
unique boards, uncounted; present-malformed
`123`/`0`/`False`/`True`/`1.5`/`["c1"]`/`[]`/`{}`/
`{"id": "c1"}` each counted once, fallback `""`,
ambiguous drops and unique board identical to clean;
fabricated literal joins (`123` vs legal component
`"123"`, `["c1"]` vs `"['c1']"`) dismantled and
counted while legal string parents still link; gating
scope (malformed parent under non-footprint/empty/
malformed key counted, both parent and key count when
both malformed, malformed value under malformed/empty/
missing/`None` parent not read/counted, legal ghost
parent still gates malformed value, non-PCB documents
never count, duplicates per record, malformed parent
never overwrites a legal link, last legal parent wins
both directions); real-fixture mutation (all 29 / PCB 7
/ Footprint-keyed 2 parentIds mutated to
`123`/`["c1"]`/`0` -> exact count 7 / 7 / 2, geometry
identical to clean because the 4 pad ids are globally
unique; `None` and `""` uncounted); cli clean has no
key, dirty counts 2, malformed-then-legal 1, both
mutated fixtures 7 and 2, non-footprint-keyed 1, no
double count despite cli's double load.

Plain runner (`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify
PYTHONPATH=src python3 tests/xxx.py`, no pytest),
all RC=0: `test_check2.py` 27 passed,
`test_check3.py` 49 passed, `test_check4.py` 42
passed. New key added to cli's dynamic malformed key
whitelist and zero-initialized stats.

## Caveats

- A board whose exporter wrote a numeric/list parentId
  and a legal string component id literally equal to the
  coerced text (`"123"`, `"['c1']"`) loses that
  component's un-disambiguated pad copper under duplicate
  pad ids; unique pad ids still resolve globally. The
  counter names the exporter bug; the fix is string ids
  at export.
- A malformed/empty parent closes the value read on the
  same record, so a malformed value there no longer
  counts value; the malformed parent itself counts.
  Malformed parentId under any non-PCB doc is not counted
  because parentId is never read there.
- The counter does not split truthy-malformed (previously
  a fabricated join or silent miss) from falsy-malformed
  (previously already `""`); the value's truthiness is
  exactly what is not trusted.
- Counting is per consumed PCB ATTR record before the key
  gate even when the record is not Footprint-keyed, so
  multiple malformed records beside a legal one count
  once per record.
- Legal string parentIds keep today's verbatim behavior
  (no strip); only non-string coercion is removed.

## Next (PX proposal)

Queue H step 43: check3 COMPONENT/PAD head `id`
counted disclosure — the smallest substantive next
silent-coercion site and the direct remaining half of
the linkage PW just pinned on the ATTR side:
`src/geotruth/check3.py` line 2280
`component_id = str(rec.head.get("id", body.get("id", "")))`
and line 2307
`primitive_id = str(rec.head.get("id", body.get("id", "")))`
(at `948bddd`). COMPONENT head id is the exact join key
`parentId` matches: even after PW, a legal string
parentId `"123"` still joins a COMPONENT whose head id
was malformed `123` coerced to `"123"`, fabricating a
component-to-footprint join from the other side; `None`
/ missing head id falls back to body id
(`rec.head.get("id", body.get("id", ""))` — note `.get`
default only applies when the key is absent, so explicit
`None` yields `str(None) == "None"`!), lists coerce
similarly, and falsy malformed collapse to `""`. PAD
head id is the primitive id used for footprint bucket
lookup, PAD_NET pad_id join, and element dedup identity,
and an empty coerced id silently skips the PAD
(`if not primitive_id: continue`). Audit needs synthetic
proof first (legal string verbatim; missing/`None`/body
fallback; `123` against legal parentId `"123"` and
`str(None) == "None"` quirk; `["p1"]`; `0`/`False`;
`PAD` empty-id skip), unset semantics (missing vs
explicit `None` differing today; fixture head ids are
legal strings), present-malformed fallback and counting
per consumed record with new dynamic keys
(`malformed_check3_component_id_inputs` /
`malformed_check3_pad_id_inputs` or one shared key),
spacing direction (dismantling fabricated component/pad
joins can drop copper under duplicate ids; unique ids
still resolve globally), and zero-case byte-identity.
Deferred beyond PX: LINE/VIA/POLY head `id`
(2413/2428/2446, same `str(rec.head.get("id", ""))`,
primitive identity/disclosure only — no join unless pad
ids; VIA/LINE/POLY element primitive_id); check2
DOCHEAD uuid via `_as_text` and join keys; check2
`float(x/y)` raises instead of coercing (crash-hardening,
not silent disclosure).
