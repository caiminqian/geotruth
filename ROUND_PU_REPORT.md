# Round PU Report

Queue H step 40: check3 DOCHEAD FOOTPRINT `uuid`
counted disclosure. Baseline `c6691b3`, code commit
`f795d68`. No push. Pre-existing modified reports
(ROUND_EQ/ES/EX/FL/HS/IA/JE) and untracked logs
untouched; code/tests staged by filename and staged
diff verified before commit. (Hand-finished after the
dispatched opencode run died silently with no edits;
HEAD verified unmoved at `c6691b3` and the working
tree clean apart from the pre-existing reports/logs
before editing, and the zero-case captured before
editing.)

## Audit: the read site and consumption gating

One read site in scope, in `src/geotruth/check3.py`
`_load_elements` DOCHEAD branch (line 2124 at
baseline):
`doc_uuid = str(body.get("uuid") or "") if doc_type
== "FOOTPRINT" else ""`. The value is the bucket key
every PAD definition under that head is filed under
(`footprint_pads[doc_uuid][primitive_id]`, last
same-id definition wins per bucket) and the join
target of the PQ ATTR Footprint `value` linkage
(`component_footprints`, read in the PCB ATTR
branch). `_resolve_pad_link` resolution order: a
Footprint ATTR value that hits a non-empty bucket
restricts to that bucket (pad id, then pad number
within it); on a bucket miss (or no ATTR link) a pad
id present in exactly one footprint bucket resolves
globally, then the unqualified bucket, then the
global-unique search again; an id present in two or
more buckets with no bucket hit does not resolve.

Proven synthetically before fixing (minimal board:
FOOTPRINT pad `p1` RECT 10x10 at x=0, PCB component
+ Footprint ATTR `fp1` + PAD_NET NET2; ambiguous
variant adds a legal `fp2` footprint pad `p1` at
x=100): legal `fp1` resolves at x=0 in both boards;
legal `""`, missing, `None`, truthy malformed `123`/
`["fp1"]`/`True`/`1.5`/`{}`-style dicts and falsy
malformed `0`/`False`/`[]` all resolve at x=0 on the
unique board (global-unique rescue — the coerced
`"123"`/`"['fp1']"` bucket is unreachable by name
but not by the global search) and all drop the pad
entirely on the ambiguous board (ATTR miss + two
buckets). No counter in any case. Two sharper
silent outcomes: the fabricated literal join —
`uuid=123` with ATTR value `"123"` (and
`uuid=["fp1"]` with `"['fp1']"`) hits the coerced
bucket and disambiguates at x=0 on the ambiguous
board, where legal `fp1` with ATTR `"123"` drops;
and distinct-bucket separation — `uuid=123` pad at
x=0 plus `uuid=456` (or `None`, or `""`) pad `p1`
at x=100 drops under ATTR `fp1`, while the same
malformed value twice (`123`+`123`) merges, last
wins, resolves at x=100. Unstripped legal `" fp1 "`
never hits the stripped ATTR value.

Fixture verified: `PCB2.epcb2` has 7 DOCHEAD (2
SYMBOL, 2 FOOTPRINT, 2 DEVICE, 1 PCB), every `uuid`
a 16-hex string, no unset form anywhere; the two
FOOTPRINT uuids are exactly the PCB ATTR Footprint
values, and the 4 pad ids (`e7`/`e8`/`e15`/`e16`)
are globally unique.

Consumption gating, in read order:

- `uuid` is read only when the PO-strict `doc_type`
  is exactly `"FOOTPRINT"`. SYMBOL/DEVICE/`""`/PCB
  heads never read it (their pads file unqualified);
  a malformed `docType` counts on the PO key
  `malformed_check3_doc_type_inputs` and pre-empts
  the uuid read; unset `docType` counts neither.
  All pinned.
- Counting is per consumed FOOTPRINT DOCHEAD
  record, including a head with no pads under it and
  a head immediately superseded by another DOCHEAD.
- Duplicate DOCHEAD: doc state is last-wins for
  records after the head, but pads already filed
  under an earlier head keep their bucket — a later
  malformed head does not revoke a legal `fp1`
  bucket, and a later legal head disambiguates over
  an earlier anonymous pad. All pinned.

## Counting rule, unset semantics, fallback decision

New `_doc_uuid` helper mirroring the PL-PS rule
shape, with the geometry-bearing decisions made
explicitly:

- Legal = string, returned verbatim (no strip,
  matching today's bucket keys; `""` is the legal
  anonymous bucket, uncounted).
- Unset: `None` and missing are the same unset,
  fallback `""` anonymous, uncounted — the
  module-wide `None`-is-unset semantics (PL-PQ).
  Justification from the fixture: every DOCHEAD
  uuid is a present string, so there is no exporter
  unset form to preserve; treating `null` as unset
  also matches today's geometry exactly (`null`
  already collapsed to `""`). This is the one case
  where unset and the old coercion coincide, so no
  behavior change hides here.
- Present-malformed (int incl. `0`, bool incl.
  `False`, float, list incl. `[]`/`["fp1"]`, dict):
  counted once per consumed FOOTPRINT DOCHEAD
  record on the new dynamic key
  `malformed_check3_doc_uuid_inputs` (nonzero only,
  surfaced via cli `check3` stats like the other
  `malformed_check3_*` keys), fallback `""`
  anonymous, never guessed from truthiness or
  coercion.
- Fallback direction: `""`, with the spacing
  reasoning stated plainly because this site is not
  disclosure-only. A unique anonymous pad resolves
  globally when unique, exactly as a unique pad in
  today's unreachable coerced bucket already does —
  so for the common single-footprint case geometry
  is unchanged and only the count is new. The
  changes are at the margins, in both directions:
  (a) merge collisions add geometry — distinct
  malformed values, and malformed vs unset/`""`,
  now share one anonymous bucket with last same-id
  definition winning, so a pad previously lost to
  two-bucket ambiguity regains its copper; added
  copper can only produce visible, dispositionable
  findings, the PT spacing-safe side (fabricated
  plating over hidden shorts, here restored pads
  over silently dropped ones); (b) the fabricated
  literal join is dismantled — `uuid=123` no longer
  answers ATTR `"123"`, so under pad-id ambiguity
  that pad stops disambiguating and its copper can
  disappear. That is the disclosed cost of removing
  a coercion-fabricated join: the exporter that
  wrote a numeric uuid and a matching string ATTR
  value was relying on `str()` to join them, and
  the counter now makes that bug visible instead of
  silently honoring it. The alternative fallbacks
  are worse: keeping the coerced string preserves
  the fabrication; a unique sentinel bucket per
  malformed head would preserve two-bucket ambiguity
  drops (hidden copper) and invent bucket identity
  the source never stated. `""` also converges
  malformed with unset/absent, as in PT.

## Zero-case

Captured before editing and re-verified after,
relative paths from repo root,
`json.dumps(sort_keys=True, ensure_ascii=False)`,
no malformed key in any output — byte-identical:

- cli `check3('tests/fixtures/pcb_wired/PCB2.epcb2')`:
  369 bytes, sha256
  `18d10b72499431f68af99e110e6e4e8441abf073de4e872077c0c9acbca0de8f`.
- `check_production('tests/fixtures/production',
  'tests/fixtures/pcb_wired/PCB2.epcb2')`: 5233
  bytes, sha256
  `2e6a60f3364aa92315d9892ab55aea4cf276fde0e409c3dcc51cc0e5ab3e69a4`
  (matches the prior-round value exactly).

## Tests

New `test_malformed_check3_doc_uuid_counted_not_guessed`
in `tests/test_check3.py` (registered in the plain
runner; count 46 -> 47), pinning on the minimal
boards above: legal `fp1` disambiguates, legal
`""` unique-resolves/ambiguous-drops, unstripped
`" fp1 "` misses, all uncounted; `None`/missing
unset with geometry identical to legal `""` on both
boards, uncounted; present-malformed `123`/
`["fp1"]`/`True`/`1.5`/`{"u": "fp1"}`/`0`/`False`/
`[]`/`{}` each counted once with unique geometry
identical to legal and ambiguous geometry identical
to anonymous; fabricated literal joins (`123` vs
ATTR `"123"`, `["fp1"]` vs `"['fp1']"`) dismantled
and counted; merge collisions (`123`+`456`,
`123`+`None`, `123`+`""`, `None`+`123`, `123`+`123`)
resolve last-wins at x=100 with exact counts 2/1/
1/1/2; duplicates (earlier legal bucket survives a
later malformed head, later legal head
disambiguates, consecutive-head last-wins both
ways, malformed heads with no pads count per
record); gating (SYMBOL/DEVICE/`""`/PCB heads never
count the malformed uuid, malformed `docType`
counts PO-only, unset `docType` counts neither);
real-fixture mutation (both FOOTPRINT uuids `123`
-> key exactly 2, geometry identical to clean;
`None` uncounted same geometry; `0` counts 2;
distinct malformed `101`/`102` count 2 and merge;
all 7 DOCHEAD uuids `123` still counts exactly 2);
cli clean has no key, dirty counts 2 on the
synthetic board and 2 on both mutated fixtures, no
double count.

Plain runner (`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify
PYTHONPATH=src python3 tests/xxx.py`, no pytest),
all RC=0: `test_check2.py` 27 passed,
`test_check3.py` 47 passed, `test_check4.py` 42
passed.

## Caveats

- A board whose exporter wrote numeric FOOTPRINT
  uuids with matching string ATTR values (the
  fabricated join) loses disambiguation wherever
  pad ids repeat across footprints; unique pad ids
  still resolve globally. The counter names the
  exporter bug; the fix is string uuids at export.
- Distinct malformed footprints merge into one
  anonymous bucket: same-id pad definitions from
  different intended footprints overwrite each
  other (last wins), so the surviving definition
  may be the wrong footprint's geometry. This is
  the chosen error direction — a visible pad with a
  counted disclosure over a silently dropped one —
  but findings around such pads need the counter
  read alongside.
- The counter does not split truthy-malformed
  (bucket renamed) from falsy-malformed (already
  anonymous, geometry unchanged); the value's
  truthiness is exactly what is not trusted.
- Remaining `str(...)` / silent-coercion sites in
  the check2/check3 loaders (grep after this round,
  line numbers at `f795d68`): check3 COMPONENT/PAD
  head `id` (2176/2203), ATTR `parentId`/`value`
  (2195/2198), LINE/VIA/POLY head `id`
  (2309/2324/2342); check2 DOCHEAD `uuid` via
  `_as_text` (368/506), join keys `str(parent)`
  (374/515), `str(symbol_part)` (379), pin-attr join
  keys `str(partId)`/`str(parentId)` (385),
  PIN/COMPONENT head `id` (390/397), component
  `partId` (391/429), `str(a.get("Symbol"))` (438),
  PCB COMPONENT/PAD `id` (517/521), PAD_NET link
  parts (544-547), `float(body.get("x"/"y"/center))`
  without disclosure (525-526/562-563, raises on
  malformed rather than coercing). The detail-dict
  sites read internally generated findings, not
  source records, and are not disclosure candidates.

## Next (PV proposal)

Queue H step 41: check3 ATTR Footprint `value`
counted disclosure — the smallest substantive
remaining site and the other half of the footprint
join PU just pinned (`src/geotruth/check3.py` line
2198 at `f795d68`: `value = str(body.get("value")
or "").strip()`, read only in a PCB document when
`parentId` is truthy and the PQ-strict `key` hits
`footprint`/`footprintuuid`/`footprintid`). Truthy
malformed `123` coerces to `"123"`, which after PU
can only join a legal string bucket literally named
`"123"` — fabricating disambiguation the source
never stated as a string — while `["fp1"]` coerces
to `"['fp1']"`, never hits, and the link silently
never forms (pads fall back to global-unique/
anonymous); falsy malformed and `null` collapse to
`""`, no link stored, equally silent, and a
malformed record never overwrites an existing link
(empty value is skipped). Single read site with the
established `malformed_check3_*_inputs` channel.
Audit needed: prove current behavior synthetically
(legal value incl. whitespace strip, missing,
`None`, `123` against a legal `"123"` bucket,
`["fp1"]`, `0`/`False`); decide unset (`None`/
missing -> no link, uncounted, mirroring PL-PQ)
and malformed fallback (`""` = no link stored,
existing link preserved — note the spacing
direction: dismantling a fabricated `"123"` join
can drop ambiguous pads, the same disclosed cost
as PU, while unique pads still resolve globally);
consumption gating (PCB-only ATTR branch, parent
truthiness and key hit both gate the read — a
malformed value under a non-footprint key or empty
parent is never read and must not count; duplicate
ATTR last-nonempty-wins); zero-case byte-identical
on the check3 fixtures. Alternatives considered and
deferred: check3 ATTR `parentId` (2195), read
before the key gate, so its counting scope (every
PCB ATTR vs footprint-key only) needs its own
audit and is better taken after the value side;
the check2/check3 join-key and head-`id` families
above, where a strict fallback changes join
semantics across many call sites at once; check2
`float(x/y)` raises instead of coercing, a
crash-hardening question rather than silent
disclosure.
