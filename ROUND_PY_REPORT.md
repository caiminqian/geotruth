# Round PY Report

Queue H step 44: check3 LINE/VIA/POLY head `id`
counted disclosure. Baseline `e75b225`, code
commit `9a22dbe`. No push. Pre-existing modified
reports (ROUND_EQ/ES/EX/FL/HS/IA/JE) and untracked
logs untouched; code/tests staged by filename and
staged diff verified before commit. Zero-case
captured before editing and re-verified after.
(The dispatched opencode died silently with no
edits; this round was hand-finished to the PX
proposal spec.)

## Audit: the three read sites and the dedup identity

Three read sites in scope, in `src/geotruth/check3.py`
`_load_elements` (lines 2540/2555/2573 at `913e039`),
all `str(rec.head.get("id", ""))`: LINE
(`Segment.primitive_id`), VIA (`Circle.primitive_id`)
and POLY/POUR/FILL (`Polygon.primitive_id`, kind
kept distinct). This was the last head-id coercion
in check3. No join key is at stake; `primitive_id`
is the exact-dedup identity (`_exact_element_key`:
non-empty id + kind + net + layer + covered layers
+ full geometry; empty id is unnamed and never
collapsed) and is disclosed verbatim in finding
details (`primitive_id_a/b`).

Old coercion, proven synthetically before editing on
minimal PCB boards (LAYER 1 TOP; coincident pairs
per kind):

- Legal `"l1"` / `" l1 "` / `"v1"` / `"p1"` verbatim;
  legal `""` unnamed, two coincident copies both kept.
- Missing head id -> `""`: two coincident copies both
  kept (dedup-exempt). Explicit `None` -> `"None"`:
  two coincident copies dedup-merged to one, and a
  `None` element dedup-merged with a legal `"None"`
  element. Missing and `None` unset forms had
  different consequences.
- Malformed `123` against legal `"123"` coincident:
  one element kept for LINE, VIA and POLY alike —
  the coerced literal made a distinct element an
  exact duplicate and it was silently dedup-dropped
  from element/island counts. `["l1"]` against legal
  `"['l1']"` likewise.
- Falsy malformed does NOT collapse here (no
  `or ""` at these sites, unlike PL-PW): `0` /
  `False` became truthy literal identities `"0"` /
  `"False"`; `True` / `1.5` / `[]` / `{}` became
  `"True"` / `"1.5"` / `"[]"` / `"{}"`.
- Findings disclosed the coerced literal as if the
  source wrote it: a malformed-`123` LINE in a
  spacing violation reported `primitive_id_a: "123"`.
- Gates before each read site differ per kind, and
  gated-out records built no element: non-PCB doc
  and empty net (all kinds), degenerate LINE
  (a == b), VIA `viaDiameter <= 0`, POLY non-copper
  layer. A non-copper-layer LINE still built an
  element (layers `()`), so its id was consumed.

Fixture distribution (`tests/fixtures/pcb_wired/PCB2.epcb2`,
PCB doc): 18 LINE and 3 VIA records, every head id a
legal JSON string; 7 netted LINE + 1 netted VIA are
consumed, no PCB-doc POLY/POUR/FILL. There is no
unset or malformed exporter form in the fixture to
preserve.

## Counting rule, unset semantics, fallback decision

New `_line_id` / `_via_id` / `_poly_id` helpers
mirroring PL-PX, with three separate dynamic keys
`malformed_check3_line_id_inputs` /
`malformed_check3_via_id_inputs` /
`malformed_check3_poly_id_inputs` (nonzero only,
surfaced through cli `check3`; the poly key covers
the whole POLY/POUR/FILL branch, one read site).
Separate keys, as PX chose for COMPONENT/PAD: the
records and the gates before consumption differ per
kind (LINE degenerate, VIA diameter, POLY
copper-layer + path), and a shared key would hide
which record kind the exporter broke.

- Legal = string returned verbatim, no strip added
  (`" l1 "` stays verbatim). Legal `""` is unnamed,
  uncounted, dedup-exempt as today.
- Unset: head missing and explicit `None` are the
  same unset, fallback `""`, uncounted. No body
  fallback: these sites never read body `id`, and
  none is invented (body id stays unread, pinned).
  Justification: module-wide `None`-is-unset
  semantics (PL-PQ), fixture head ids are legal
  strings, and `"None"` was a `str()` artifact, not
  an identity; unifying removes the missing-vs-`None`
  split (explicit `None` no longer merges with a
  legal `"None"`).
- Present-malformed (int incl. `0`, bool incl.
  `False`, float, list incl. `[]`, dict): counted
  once per consumed record, fallback `""` unnamed,
  never guessed.

Counting scope is per consumed element record: the
helpers sit at element construction, after every
gate. PCB-doc gate and empty-net gate apply to all
three kinds; LINE counts only past the degenerate
(a == b) gate (a non-copper-layer LINE still builds
an element and counts); VIA only past
`viaDiameter > 0`; POLY/POUR/FILL only past the
copper-layer gate and a path parsing to >= 3 points.
Gated-out records never read id and do not count,
matching the degenerate-LINE layerId precedent.
Duplicates count per consumed record; a malformed
fallback `""` is dedup-exempt, so two malformed
coincident elements are both kept and both counted,
while a true legal duplicate still dedups uncounted.

## Spacing direction and fallback reasoning

- Fallback `""` unnamed restores the element the
  coercion silently dedup-dropped: malformed `123`
  coincident with legal `"123"` now keeps both
  elements, so element/island counts and any
  findings grow on the visible, spacing-safe side,
  with the counter disclosing the exporter bug.
  Geometry itself never changes: the malformed
  element was always built; only its identity (and
  finding disclosure) was fabricated.
- Findings now disclose `""` for a malformed-id
  element instead of the coerced literal `"123"` /
  `"['l1']"` / `"None"` the source never wrote.
- `None` head ids become unnamed instead of
  `"None"`: coincident `None` elements are no
  longer dedup-merged, and no longer merge with a
  legal `"None"`; geometry change is confined to
  records whose exporter wrote explicit `null` head
  id, uncounted as unset per PL-PQ.

## Zero-case

Captured before editing and re-verified after,
relative paths from repo root,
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

New `test_malformed_check3_line_via_poly_id_counted_not_guessed`
in `tests/test_check3.py` (registered in the plain
runner; count 50 -> 51), pinning on the minimal
boards above: legal `"x1"`/`"123"`/`" x1 "` verbatim
uncounted per kind, legal `""` unnamed with both
coincident copies kept; missing/`None` unset
uncounted, both copies kept, `None` no longer merges
with legal `"None"`, body id never read;
present-malformed `123`/`0`/`False`/`True`/`1.5`/
`["l1"]`/`[]`/`{}` counted once on its own key only
(full set LINE, representative VIA/POLY, POUR/FILL
kind preserved under the poly key), fallback `""`;
dedup-drop dismantled per kind (malformed `123` +
legal `"123"` keeps both, two malformed coincident
kept and counted 2, true legal duplicate still
dedups uncounted); gates uncounted (non-PCB doc and
no-net per kind, degenerate LINE, VIA diameter
0/-5, POLY non-copper layer, path < 3 points) while
non-copper-layer LINE counts; finding detail
discloses `""` not `"123"`; real-fixture mutation
(consumed 7 LINE + 1 VIA head ids to
`123`/`["l1"]`/`0` -> exact counts 7 / 1, no poly
key, all 12 elements kept unnamed; `None`/`""`
uncounted with same elements); cli clean has none
of the three keys, dirty board counts 1+1+1, mutated
fixture 7 and 1, no double count despite cli's
double load.

Plain runner (`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify
PYTHONPATH=src python3 tests/xxx.py`, no pytest),
all RC=0: `test_check2.py` 27 passed,
`test_check3.py` 51 passed, `test_check4.py` 42
passed. All three new keys added to cli's dynamic
malformed key whitelist and zero-initialized stats.

## Caveats

- A board whose exporter wrote numeric/list head
  ids on coincident elements now keeps elements the
  coercion used to dedup-drop, so element/island
  counts and findings can grow; that is the
  disclosed, spacing-safe direction, and the
  counters name the exporter bug (fix: string ids).
- The poly key does not split POLY from POUR/FILL
  (one read site, kind preserved on the element),
  and no key splits truthy from falsy malformed.
- Malformed-id elements are unnamed, so they can
  never exact-dedup against anything, including a
  genuinely repeated malformed row; repeated rows
  count per record and stay as separate elements,
  exactly as missing/`""` ids already behaved.
- Legal string ids keep today's verbatim behavior
  (no strip); only non-string coercion and the
  `None`-vs-missing split are removed. Head-id
  coercion in check3 is now closed; remaining
  silent coercions are in check2 (below).

## Next (PZ proposal)

Queue H step 45: check2 DOCHEAD `uuid` via
`_as_text` counted disclosure — the smallest
substantive next silent-coercion site:
`src/geotruth/check2.py` lines 368/506 at `9a22dbe`
`current_doc_uuid = _as_text(body.get("uuid"))`
(schematic and PCB loaders), where `_as_text`
coerces non-strings with `str()` and strips. The
uuid keys the symbol/footprint model buckets that
component Symbol/Footprint attrs join against, so a
malformed numeric/list uuid coerced to its literal
text can fabricate or break that join silently,
and explicit `None` vs missing unset forms need
the same audit. Audit needs synthetic proof first
(legal verbatim vs strip; missing vs `None`; `123`
vs legal `"123"` join; `["u1"]`; `0`/`False`;
gating per loader), unset semantics, present-
malformed fallback (unnamed bucket vs skip) with
shared vs per-loader keys decided and justified,
and zero-case byte-identity. Deferred beyond PZ:
check2 remaining join keys (COMPONENT/PAD head id
`str(... or ...)` at lines 517/521, partId/parentId
coercions); check2 `float(x/y)` raises instead of
coercing (crash-hardening, not silent disclosure).
