# Round PT Report

Queue H step 39: check3 PAD `plated` counted
disclosure. Baseline `bf85f03`, code commit `414b0a3`.
No push. Pre-existing modified reports
(ROUND_EQ/ES/EX/FL/HS/IA/JE) and untracked logs
untouched; code/tests staged by filename and staged
diff verified before commit. (Hand-finished after the
dispatched opencode run died silently with no edits;
HEAD verified unmoved at `bf85f03` and the working
tree clean apart from the pre-existing reports/logs
before editing, and the zero-case captured before
editing.)

## Audit: the read site and consumption gating

One read site in scope, in `src/geotruth/check3.py`
PAD definition branch (line 2161 at baseline):
`plated=bool(body.get("plated", True))`, landing in
`_PadDef.plated`. Consumption: `_pad_element` returns
`None` for an unplated pad at any layer (the copper
is deleted outright, not merely de-layered), and
`_pad_copper_layers` spans all copper layers for a
plated `MULTI` (12) pad, the pad's own layer
otherwise.

Proven synthetically before fixing (minimal board:
FOOTPRINT pad `p1` RECT 10x10, copper layers 1/2,
component + Footprint ATTR + PAD_NET NET2; run at
layer 12 and layer 1, same outcomes): legal `True`
-> PAD element, layers `(1, 2)` at MULTI / `(1,)` at
layer 1; legal `False` -> no element; missing ->
plated (the `True` default); `None` -> no element;
truthy malformed `"false"`/`"true"`/`"0"`/`1`/`1.5`/
`[False]`/`{"p": False}` -> plated element; falsy
malformed `""`/`0`/`0.0`/`[]`/`{}` -> no element. No
counter in any case. So the three unset-ish forms
(missing / `null` / falsy malformed) silently split
plated/unplated/unplated, and a string `"false"`
fabricates a plated through-hole. Unlike PL-PS this
site is not disclosure-only under any strict rule:
some currently-silent values must change geometry,
so the fallback direction is the round's real
decision (below).

Fixture verified: `PCB2.epcb2` has 4 PAD records,
all in FOOTPRINT docs, all `plated=True` on layer 1.

Consumption gating, in read order:

- PAD records are consumed in every doc type — the
  branch runs before the `doc_type != "PCB"` gate;
  FOOTPRINT pads bucket by `doc_uuid`, all other doc
  types (SYMBOL/PCB/`""` pinned) fall into the
  unqualified bucket, and bucket choice does not gate
  the `plated` read. This matches PP (`padType`),
  opposite of PQ's PCB-only ATTR gate.
- An empty primitive id skips the record before the
  read (pinned: malformed `plated` there never
  counts, no element).
- Duplicate pad ids are last-wins per bucket, but
  counting is per consumed PAD record: an overwritten
  malformed record still counts, and a malformed
  record neither un-plates a preceding legal `True`
  (fallback `True`, then overwritten or not) nor
  plates over a following legal `False`. All pinned.

## Counting rule, unset semantics, fallback decision

New `_pad_plated` helper mirroring the PL-PS rule
shape, with the geometry-bearing decisions made
explicitly:

- Legal = JSON boolean, returned verbatim. Explicit
  `False` is now the sole un-plating form (mounting
  holes and other non-plated pads keep working
  exactly as today).
- Unset: `None` and missing are the same unset,
  fallback the existing default `True`, uncounted —
  the module-wide `None`-is-unset semantics (mirror,
  layer id, PL-PQ). This deliberately ends the
  missing-plated / `null`-unplated split: an exporter
  writing `null` for "not specified" no longer
  deletes the pad's copper. Disclosed behavior
  change, spacing-safe direction.
- Present-malformed (string incl. `"false"`/`""`, int
  incl. `0`/`1`, float, list incl. `[]`/`[False]`,
  dict): counted once per consumed PAD record on the
  new dynamic key
  `malformed_check3_pad_plated_inputs` (nonzero only,
  surfaced via cli `check3` stats like the other
  `malformed_check3_*` keys), fallback `True`, never
  guessed from truthiness.
- Fallback direction: `True`, the spacing-safe side.
  Un-plating deletes copper and can hide a short —
  the failure a spacing checker must not introduce —
  while fabricated plating can only add visible,
  dispositionable findings. `True` also matches the
  missing-field default the loader already assumes,
  so malformed and absent converge instead of
  splitting. (The mirror helper's `False` fallback is
  not the precedent here: non-mirrored is the neutral
  transform, unplated is copper deletion.) Net dirty
  geometry change: truthy malformed unchanged (count
  only); falsy malformed and `null` regain their
  copper, now counted (malformed) or unset (`null`).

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

New `test_malformed_check3_pad_plated_counted_not_guessed`
in `tests/test_check3.py` (registered in the plain
runner; count 45 -> 46), pinning on the minimal board
above: legal `True` spans `(1, 2)` at MULTI and
`(1,)` at layer 1, legal `False` builds nothing at
either layer, both uncounted; `None`/missing unset
with geometry identical to legal `True`, uncounted;
present-malformed `"false"/"true"/"0"/""/0/1/0.0/
1.5/[False]/[]/{"p": False}/{}` each counted once
with geometry identical to legal `True`; duplicates
count per record (malformed-then-`False`: count 1,
no element; `False`-then-malformed: count 1, plated;
malformed+malformed: count 2; legal last-wins both
ways, uncounted); empty primitive id skips before
the read (no count); doc-type non-gating
(SYMBOL/PCB/`""` heads: legal resolves, malformed
counts, same geometry); real-fixture mutation (all
4 PAD `plated` = `123` -> key exactly 4, geometry
identical to clean and to the `None` mutation,
`None` uncounted; `0` mutation counts 4 with clean
geometry; `False` mutation really removes the pad
copper); cli clean has no key, dirty counts 2 on the
synthetic board and 4 on the mutated fixture, no
double count.

Plain runner (`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify
PYTHONPATH=src python3 tests/xxx.py`, no pytest),
all RC=0: `test_check2.py` 27 passed,
`test_check3.py` 46 passed, `test_check4.py` 42
passed.

## Caveats

- A board whose exporter wrote `plated: 0` or
  `plated: "false"` for genuine non-plated pads now
  gets those pads back as copper (counted, so the
  exporter bug is visible) and may see new findings
  around mounting holes until the exporter writes
  real booleans. That is the chosen error direction:
  visible false findings over hidden shorts.
- The counter does not split fabricated-plating
  (truthy malformed, geometry unchanged) from
  restored copper (falsy malformed); the value's
  truthiness is exactly what is not trusted.
- Remaining `str(...)` / silent-coercion sites in the
  check2/check3 loaders (grep after this round, line
  numbers at `414b0a3`): check3 DOCHEAD FOOTPRINT
  `uuid` (2124), COMPONENT/PAD head `id`
  (2127/2154), ATTR `parentId`/`value` (2146/2149),
  LINE/VIA/POLY head `id` (2260/2275/2293); check2
  join keys `str(parent)` (374/515), pin-attr join
  keys `str(partId)`/`str(parentId)` (385),
  PIN/COMPONENT head `id` (390/397), component
  `partId` (391/429), PCB COMPONENT/PAD `id`
  (517/521), PAD_NET link parts (544-547),
  `float(body.get("x"/"y"/center))` without
  disclosure (525-526/562-563, raises on malformed
  rather than coercing). The detail-dict sites read
  internally generated findings, not source records,
  and are not disclosure candidates.

## Next (PU proposal)

Queue H step 40: check3 DOCHEAD FOOTPRINT `uuid`
counted disclosure — the smallest substantive
remaining site (`src/geotruth/check3.py` line 2124
at `414b0a3`: `doc_uuid = str(body.get("uuid") or
"") if doc_type == "FOOTPRINT" else ""`). It is the
bucket key every FOOTPRINT pad definition is filed
under and the join target of the PQ ATTR `value`
linkage: truthy malformed `123`/`["fp1"]` coerces to
`"123"`/`"['fp1']"`, a bucket no legal ATTR value
names (unless an exporter also wrote the literal
string, fabricating the join), so the footprint's
pads silently fall back to anonymous/global-unique
resolution; falsy malformed and `null` collapse to
`""`, the anonymous bucket, equally silent. Single
read site, read only under a legal `"FOOTPRINT"`
docType (PO already counts malformed docType), with
the established `malformed_check3_*_inputs` channel.
Audit needed: prove current behavior synthetically
(legal uuid, missing, `None`, `123`, `["fp1"]`, `0`/
`False`); decide unset (`None`/missing -> `""`
anonymous, uncounted, mirroring PL-PQ) and malformed
fallback (`""` anonymous — note this can *add*
geometry versus today, since anonymous pads resolve
globally when unique, whereas a coerced `"123"`
bucket is unreachable; spacing direction of that
change needs the same explicit reasoning as PT);
consumption gating (uuid read only on FOOTPRINT
heads, duplicate DOCHEAD last-wins state, pads filed
under earlier heads keep their bucket); zero-case
byte-identical on the check3 fixtures. Alternatives
considered and deferred: the check2/check3 join-key
sites (`partId`/`parentId`/head `id` above), where a
strict fallback changes join semantics across many
call sites at once and each key family needs its own
audit; check3 ATTR `parentId`/`value` (2146/2149),
the other half of the footprint join, better taken
after the uuid bucket side is pinned; check2
`float(x/y)` raises instead of coercing, a
crash-hardening question rather than silent
disclosure.
