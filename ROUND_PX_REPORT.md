# Round PX Report

Queue H step 43: check3 COMPONENT/PAD head `id`
counted disclosure. Baseline `1181ce8`, code
commit `913e039`. No push. Pre-existing modified
reports (ROUND_EQ/ES/EX/FL/HS/IA/JE) and untracked
logs untouched; code/tests staged by filename and
staged diff verified before commit. Zero-case
captured before editing and re-verified after.
(The dispatched opencode died silently with no
edits; this round was hand-finished to the PW
proposal spec.)

## Audit: the two read sites and both join halves

Two read sites in scope, in `src/geotruth/check3.py`
`_load_elements` (lines 2280/2307 at `948bddd`):

`component_id = str(rec.head.get("id", body.get("id", "")))`
`primitive_id = str(rec.head.get("id", body.get("id", "")))`

COMPONENT (PCB doc only) keys `components`, the
exact join key ATTR `parentId` (PW) and the PAD_NET
component segment (PK) match. PAD (any doc) keys the
footprint bucket `footprint_pads[doc_uuid]` (or
`unqualified_pads`), the join target of the PAD_NET
pad-id segment (PJ); element dedup identity itself
comes from the link side (`link.pad_id`), so the PAD
key decides only whether a link can hit the pad
definition. An empty coerced PAD id silently skips
the record (`if not primitive_id: continue`).

Old coercion, proven synthetically before editing on
minimal boards (FOOTPRINT docs `fp1` pad p1 at x=0
and `fp2` pad p1 at x=100, PCB component plus ATTR
Footprint `fp1` plus PAD_NET to p1, PAD num `9` vs
link number `1` so by-number fallback cannot rescue
a missed id join; min_x -5 when fp1 resolves, `[]`
when dropped):

- COMPONENT legal `"c1"` -> -5; missing head with
  body id `"c1"` -> -5 (body fallback), both
  uncounted.
- COMPONENT head `123` against legal string
  parentId/link `"123"` -> -5: the coercion
  fabricated the component-to-footprint join from
  the other side, the half PW left open. `["c1"]`
  against literal `"['c1']"` -> -5 likewise.
- COMPONENT explicit `None` head with body `"c1"`:
  parent/link `"c1"` -> `[]`, parent/link `"None"`
  -> -5. `.get` default applies only when the key
  is absent, so `None` became `str(None) == "None"`
  and blocked the body fallback; missing and `None`
  unset forms had different consequences.
- Falsy malformed does NOT collapse here (no
  `or ""` at these sites, unlike PL-PW): head `0` /
  `False` became truthy literal keys `"0"` /
  `"False"` and joined matching legal strings -> -5.
  Only legal `""` head (body unread) and double
  missing produced `""`, still stored in
  `components[""]`.
- PAD legal `"p1"`, missing head with body `"p1"`
  -> -5. Head `123` / `["p1"]` / `0` / `False`
  against legal link `"123"` / `"['p1']"` / `"0"` /
  `"False"` -> -5 each (fabricated literal joins;
  falsy malformed never triggered the empty skip).
- PAD explicit `None` head with body `"p1"`: link
  `"p1"` -> `[]`, link `"None"` -> -5 (same quirk).
  Legal `""` head with body `"p1"`, and double
  missing/`""`, -> `[]` via the empty-id skip.

Fixture distribution (`tests/fixtures/pcb_wired/PCB2.epcb2`):
2 COMPONENT and 4 PAD records, every head id a
legal JSON string, no body `id` anywhere. There is
no unset or malformed exporter form in the fixture
to preserve.

## Counting rule, unset semantics, fallback decision

New `_component_id` / `_pad_id` helpers mirroring
PL-PW and check4 PE/PF, with two separate dynamic
keys `malformed_check3_component_id_inputs` /
`malformed_check3_pad_id_inputs` (nonzero only,
surfaced through cli `check3`): the records, gates
(PCB-only vs any-doc) and consequences (converge
vs skip) differ, and a shared key would hide which
side of the join the exporter broke; check4 PE/PF
already split the same pair.

- Legal = string returned verbatim, no strip added
  (`" c1 "` / `" p1 "` stay verbatim). Legal `""` is
  an empty key: body id unread, uncounted.
- Unset: head missing and explicit `None` are the
  same unset and fall back to body `id`, itself
  judged by the same rule (body missing/`None`
  unset, uncounted). Justification: module-wide
  `None`-is-unset semantics (PL-PQ), fixture head
  ids are legal strings with no body id, and
  `"None"` was a `str()` artifact, not an identity;
  unifying removes the missing-vs-`None` split.
- Present-malformed (int incl. `0`, bool incl.
  `False`, float, list incl. `[]`, dict), whether
  head or the consumed body: counted once per
  consumed record, fallback `""`, never guessed.
  Head present and non-`None` judges head only:
  a malformed head does not read body id (different
  namespace, no identity guessing; check4 PE/PF
  precedent), and a malformed body under a legal or
  malformed head is unread and uncounted, so double
  anomalies never double count.

Counting scope: COMPONENT counts only in PCB docs
(existing gate; non-PCB COMPONENT never reads id).
PAD counts in any doc, including before any
DOCHEAD and in the PCB doc (unqualified bucket),
matching its existing ungated consumption.
Duplicates count per consumed record; same-id
overwrite does not revoke the first consumption.
A skipped malformed PAD never reads num/layerId/
plated on the same record (existing read order),
so those counters stay silent; a malformed-id
COMPONENT still consumes x/y/angle/mirror (no new
skip), so same-record position counting is
unchanged.

Fallbacks differ by site, deliberately:

- COMPONENT `""` converges with legal `""`/unset
  in `components[""]` (PU anonymous-bucket
  pattern), rather than adding an empty-id skip
  like check4 PF. Check3 today stores the empty-key
  component, so skipping would change legal
  `""`/missing geometry and same-record field
  consumption beyond the malformed scope. Empty
  parentId still cannot store a footprint link,
  but an empty PAD_NET component segment (legal
  empty or malformed-fallback, the latter counted
  on its own key) can hit the converged key and a
  unique pad still resolves globally: visible
  copper on the spacing-safe side, with the counter
  disclosing the convergence. Converged records
  overwrite last-write-wins.
- PAD `""` triggers the existing empty-id skip and
  drops the pad definition, exactly as legal `""`
  does today; no anonymous pad bucket is invented
  because the empty skip is the established
  no-identity semantics for pads.

## Spacing direction and fallback reasoning

- Dismantling a fabricated literal join (COMPONENT
  head `123` vs legal `"123"`, PAD head `123` vs
  legal PAD_NET segment `"123"`) drops that
  component's/pad's copper even when the pad id is
  globally unique: `_resolve_pad_link` looks the
  component up first and the pad definition is
  gone, so the unique-pad global fallback (which
  rescues a missing footprint link, PU/PV/PW) does
  not rescue a missing component/pad identity.
  That is the disclosed cost of removing a
  coercion-fabricated join; the counter names the
  exporter bug and the fix is string ids at export.
- A malformed PAD removed from one footprint bucket
  can make a duplicate pad id globally unique, so
  the linked component resolves to the other
  bucket's copper (pinned: fp1 malformed, fp2 p1,
  min_x moves -5 -> 95): copper restored/moved on
  the visible, spacing-safe side. By-number
  fallback inside the linked bucket can likewise
  still rescue the link (pinned).
- Malformed COMPONENT convergence under `""` can
  keep/restore copper via an empty link segment
  (above), never via the coerced literal; a
  malformed component never overwrites a legal
  named component, and vice versa.
- `None` head now reaching a legal body id restores
  joins the `"None"` artifact silently broke;
  geometry change is confined to records whose
  exporter wrote explicit `null` head id plus a
  legal body id, uncounted as unset per PL-PQ.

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

New `test_malformed_check3_component_pad_id_counted_not_guessed`
in `tests/test_check3.py` (registered in the plain
runner; count 49 -> 50), pinning on the minimal
boards above (PAD num `9` vs link number `1` unless
by-number rescue is the point): legal `"c1"`/`"123"`/
`" c1 "` and `"p1"`/`"123"`/`" p1 "` verbatim
uncounted, spaced ids join only spaced keys; head
missing/`None` -> body `"c1"`/`"p1"` joins, body
missing/`None`/`""` unset uncounted (COMPONENT
empty-key convergence resolves via empty segment on
unique board, drops ambiguous; PAD skips), explicit
`None` no longer joins `"None"`; legal `""` head
body unread (legal/malformed body alike), legal head
malformed body unread; present-malformed
`123`/`0`/`False`/`True`/`1.5`/`["c1"]`/`[]`/`{}`
each counted once on its own key, fabricated literal
joins dismantled on ambiguous and unique boards,
malformed head never reads legal/malformed body (no
double count), malformed body counted only when head
missing/`None`; COMPONENT same-record malformed x
still counts position; duplicates per record,
malformed never overwrites legal named component/pad,
`""` convergence last-write-wins both directions,
later legal pad restores resolution; non-PCB
COMPONENT never counts, PAD before DOCHEAD and in
PCB doc counts; skipped malformed PAD counts no
num/plated/layerId; spacing direction (fp1 malformed
pad -> fp2 copper at 95, by-number rescue at 15);
real-fixture mutation (2 COMPONENT / 4 PAD head ids
to `123`/`["c1"]`/`0` -> exact count 2 / 4, all 4 PAD
elements drop, 7 LINE + 1 VIA remain; `None`/`""`
uncounted with same loss); cli clean has neither
key, dirty board counts 1+1, mutated fixtures 2 and
4, no double count despite cli's double load.

Plain runner (`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify
PYTHONPATH=src python3 tests/xxx.py`, no pytest),
all RC=0: `test_check2.py` 27 passed,
`test_check3.py` 50 passed, `test_check4.py` 42
passed. Both new keys added to cli's dynamic
malformed key whitelist and zero-initialized stats.

## Caveats

- A board whose exporter wrote a numeric/list head
  id and legal string join keys literally equal to
  the coerced text (`"123"`, `"['c1']"`, `"0"`,
  `"False"`, `"None"`) loses that component's/pad's
  copper, unique pad ids included. The counters
  name the exporter bug; the fix is string ids.
- COMPONENT fallback `""` converges with legal
  `""`/unset under one key, last-write-wins, and an
  empty PAD_NET component segment can still resolve
  it; this is disclosed convergence (PU pattern),
  not a guessed identity, but two malformed
  components cannot both keep copper.
- A malformed PAD definition is dropped outright;
  only by-number fallback in the linked bucket or
  a now-globally-unique duplicate pad id can keep
  copper on that link, possibly from another
  footprint bucket.
- The counters do not split head-malformed from
  consumed-body-malformed, nor truthy from falsy
  malformed; which value was consumed is exactly
  what the fallback chain already pins.
- Legal string ids keep today's verbatim behavior
  (no strip); only non-string coercion and the
  `None`-blocks-body artifact are removed.

## Next (PY proposal)

Queue H step 44: check3 LINE/VIA/POLY head `id`
counted disclosure — the smallest substantive next
silent-coercion site and the last head-id coercion
in check3: `src/geotruth/check3.py` lines
2540/2555/2573 at `913e039`
`str(rec.head.get("id", ""))` for LINE, VIA and
POLY/POUR/FILL element `primitive_id`. No join key
is at stake, but `primitive_id` is the exact-dedup
identity (`_exact_element_key`): malformed `123`
coerced to `"123"` can make a distinct coincident
element an exact duplicate of a legal `"123"`
element and silently drop it from element/island
counts, explicit `None` becomes `"None"` while
missing becomes `""` (unnamed, dedup-exempt), and
findings disclose the coerced literal as if the
source wrote it. Audit needs synthetic proof first
(legal verbatim; missing vs `None`; `123` vs legal
`"123"` dedup collapse; `["l1"]`; `0`/`False`;
gating: net/degenerate/layer gates before each read
site differ per kind, so counting scope is per
consumed element record), unset semantics (missing
vs explicit `None` differing today; fixture head
ids legal strings), present-malformed fallback
`""` (unnamed, dedup-exempt: restores the dropped
duplicate on the visible side) with one shared or
per-kind dynamic keys decided and justified, and
zero-case byte-identity. Deferred beyond PY: check2
DOCHEAD uuid via `_as_text` and join keys; check2
`float(x/y)` raises instead of coercing
(crash-hardening, not silent disclosure).
